"""Inicializa una base PostgreSQL 16 en la nube (p. ej. Neon.tech) con migraciones, roles RLS,
almacenamiento WORM en Postgres, PKI y todos los datos sintéticos de demostración.

Uso desde `proyecto/services/core-api`:

    uv run python -m herramientas.inicializar_nube "postgresql://usuario:clave@ep-xxx.neon.tech/neondb?sslmode=require"
"""
import base64
import os
import secrets
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

RAIZ_PROYECTO = Path(__file__).resolve().parents[4]
MIGRACIONES = RAIZ_PROYECTO / "persistence" / "postgres"
SALIDA_DESPLIEGUE = RAIZ_PROYECTO / "infrastructure" / "despliegue"

ROLES_APP = [
    ("app_nucleo", "rol_app_nucleo"),
    ("app_auth", "rol_auth"),
    ("app_odr", "rol_app_odr"),
    ("app_judicial", "rol_app_judicial"),
    ("app_admin", "rol_app_admin"),
    ("app_canalizador", "rol_canalizador"),
    ("app_tareas", "rol_tareas"),
]

SQL_ALMACEN_WORM = """
BEGIN;
CREATE TABLE IF NOT EXISTS nucleo_comun.objeto_almacen (
    bucket text NOT NULL,
    clave text NOT NULL,
    version_id text NOT NULL,
    tipo_contenido text NOT NULL DEFAULT 'application/pdf',
    datos bytea NOT NULL,
    bloqueo_worm boolean NOT NULL DEFAULT false,
    retener_hasta timestamptz,
    creado_en timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (bucket, clave, version_id)
);

CREATE OR REPLACE FUNCTION nucleo_comun.proteger_objeto_worm() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF OLD.bloqueo_worm AND (OLD.retener_hasta IS NULL OR OLD.retener_hasta > now()) THEN
        RAISE EXCEPTION 'Objeto inmutable (WORM COMPLIANCE): no puede modificarse ni eliminarse durante su retención';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS tr_objeto_almacen_worm ON nucleo_comun.objeto_almacen;
CREATE TRIGGER tr_objeto_almacen_worm
BEFORE UPDATE OR DELETE ON nucleo_comun.objeto_almacen
FOR EACH ROW EXECUTE FUNCTION nucleo_comun.proteger_objeto_worm();

GRANT SELECT, INSERT, UPDATE, DELETE ON nucleo_comun.objeto_almacen TO rol_auth, rol_app_odr, rol_app_judicial, rol_tareas;
COMMIT;
"""


def _dsn_directo(dsn: str) -> tuple[str, str, int, str]:
    u = urlparse(dsn.strip())
    if not u.hostname or not u.path or u.path == "/":
        raise ValueError("La URL debe tener el formato postgresql://usuario:password@host/base?sslmode=require")
    # En Neon, quitar '-pooler' usa la conexión directa para DDL/CREATE ROLE y SET LOCAL ROLE sin restricciones.
    host_directo = u.hostname.replace("-pooler.", ".")
    netloc = u.netloc.replace(u.hostname, host_directo)
    query = u.query if "sslmode=" in u.query else ("sslmode=require" if not u.query else f"{u.query}&sslmode=require")
    limpio = urlunparse((u.scheme, netloc, u.path, u.params, query, u.fragment))
    return limpio, host_directo, u.port or 5432, u.path.lstrip("/")


def _leer_env_existente(ruta: Path) -> dict[str, str]:
    if not ruta.exists():
        return {}
    datos: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if "=" in linea and not linea.startswith("#"):
            k, v = linea.split("=", 1)
            datos[k.strip()] = v.strip()
    return datos


def main() -> int:
    if len(sys.argv) < 2:
        print("Uso: uv run python -m herramientas.inicializar_nube \"postgresql://...\"")
        return 1

    dsn_owner, pg_host, pg_port, pg_db = _dsn_directo(sys.argv[1])
    SALIDA_DESPLIEGUE.mkdir(parents=True, exist_ok=True)
    ruta_vars = SALIDA_DESPLIEGUE / "variables-render.env"
    ruta_creds = SALIDA_DESPLIEGUE / "credenciales-nube.txt"

    previas = _leer_env_existente(ruta_vars)
    pg_app_password = previas.get("SJI_PG_PASSWORD") or secrets.token_urlsafe(24)
    jwt_clave = previas.get("SJI_JWT_CLAVE") or secrets.token_urlsafe(36)
    llave_cifrado = previas.get("SJI_LLAVE_CIFRADO") or base64.b64encode(secrets.token_bytes(32)).decode()

    print(f"1/4 Conectando a {pg_host}:{pg_port}/{pg_db} ...")
    with psycopg.connect(dsn_owner, autocommit=True, row_factory=dict_row) as conn:
        ya_migrada = conn.execute(
            "SELECT 1 FROM information_schema.tables WHERE table_schema='nucleo_comun' AND table_name='usuario'"
        ).fetchone()
        if not ya_migrada:
            for archivo in sorted(MIGRACIONES.glob("0*.sql")):
                print(f"    -> Aplicando {archivo.name}")
                conn.execute(archivo.read_text(encoding="utf-8"))
        else:
            print("    -> Esquema base ya existe; se conservan las migraciones aplicadas.")

        print("2/4 Configurando tabla WORM en PostgreSQL y roles RLS de aplicación ...")
        conn.execute(SQL_ALMACEN_WORM)
        usuario_actual = conn.execute("SELECT current_user AS u").fetchone()["u"]
        for login, rol in ROLES_APP:
            existe = conn.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (login,)).fetchone()
            if not existe:
                conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(login), sql.Literal(pg_app_password)))
            else:
                conn.execute(sql.SQL("ALTER ROLE {} WITH LOGIN PASSWORD {}").format(sql.Identifier(login), sql.Literal(pg_app_password)))
            conn.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(rol), sql.Identifier(login)))
            conn.execute(sql.SQL("GRANT {} TO {}").format(sql.Identifier(rol), sql.Identifier(usuario_actual)))

    print("3/4 Sembrando PKI, cuentas de todos los roles, expedientes y convenios firmados ...")
    pki_tmp = Path(tempfile.mkdtemp(prefix="sji-pki-nube-"))
    os.environ.update({
        "SJI_PG_OWNER_DSN": dsn_owner,
        "SJI_CREDENCIALES_PATH": str(ruta_creds),
        "SJI_PG_HOST": pg_host,
        "SJI_PG_PORT": str(pg_port),
        "SJI_PG_DB": pg_db,
        "SJI_PG_PASSWORD": pg_app_password,
        "SJI_PG_SSLMODE": "require",
        "SJI_JWT_CLAVE": jwt_clave,
        "SJI_LLAVE_CIFRADO": llave_cifrado,
        "SJI_ALMACEN_MODO": "postgres",
        "SJI_PKI_DIR": str(pki_tmp),
        "SJI_SEMBRAR_DEMO": "false",
        "SJI_TAREAS_INTEGRADAS": "false",
    })

    from compartido.bd import cerrar_pools
    from compartido.config import config
    config.cache_clear()
    from compartido.firma.pki_local import inicializar as pki_init
    from herramientas import poblar_demo, sembrar

    poblar_demo.CREDENCIALES = ruta_creds
    try:
        pki_init()
        sembrar.main()
        poblar_demo.main()
    finally:
        cerrar_pools()

    print("4/4 Guardando variables listas para Render ...")
    variables = "\n".join([
        "# Variables listas para copiar en Render (Environment -> Add from .env)",
        f"SJI_PG_HOST={pg_host}",
        f"SJI_PG_PORT={pg_port}",
        f"SJI_PG_DB={pg_db}",
        f"SJI_PG_PASSWORD={pg_app_password}",
        "SJI_PG_SSLMODE=require",
        f"SJI_JWT_CLAVE={jwt_clave}",
        f"SJI_LLAVE_CIFRADO={llave_cifrado}",
        "SJI_ALMACEN_MODO=postgres",
        "SJI_PKI_DIR=/tmp/sji-pki",
        "SJI_TAREAS_INTEGRADAS=true",
        "SJI_MODO_DEMO_NUBE=true",
        "SJI_SMTP_HOST=desactivado",
        "SJI_IA_URL=http://127.0.0.1:9",
        "SJI_ORIGEN_WEB=https://TU-APP.vercel.app",
        "SJI_URL_WEB=https://TU-APP.vercel.app",
        "",
    ])
    ruta_vars.write_text(variables, encoding="utf-8")
    print("\n============================================================")
    print("BASE DE DATOS EN NEON LISTA Y POBLADA CON DATOS DEMO")
    print(f"- Credenciales para ti y tu profesor: {ruta_creds}")
    print(f"- Variables listas para Render:       {ruta_vars}")
    print("============================================================")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
