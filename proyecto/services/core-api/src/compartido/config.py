"""Configuración por variables de entorno (prefijo SJI_)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SJI_", env_file=Path(__file__).resolve().parents[2] / ".env", extra="ignore")

    pg_host: str = "localhost"
    pg_port: int = 5433
    pg_db: str = "sji"
    pg_password: str
    pg_sslmode: str = "prefer"
    jwt_clave: str
    llave_cifrado: str
    duracion_sesion_min: int = 15
    origen_web: str = "http://localhost:5173"
    url_web: str = "http://localhost:5173"          # base de los enlaces en correos
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    remitente: str = "Plataforma Jurídica Inteligente <avisos@plataforma-juridica.test>"
    plazo_invitacion_dias: int = 10
    intervalo_tareas_s: int = 15
    # Almacén de objetos: "s3" (RustFS/S3 compatible) o "postgres" (tabla WORM en Neon/PostgreSQL para nube gratuita).
    almacen_modo: str = "s3"
    s3_url: str = "http://localhost:9000"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    bucket_documentos: str = "sji-documentos"     # con Object Lock (WORM)
    bucket_trabajo: str = "sji-trabajo"           # borradores en proceso de firma
    retencion_dias: int = 30                      # demostración; en producción la fija la política documental
    ia_url: str = "http://localhost:8001"
    ia_token: str = ""
    ia_timeout_s: float = 30.0
    sembrar_demo: bool = False                    # solo entorno local: siembra datos sintéticos al arrancar si faltan
    tareas_integradas: bool = False               # ejecuta tareas en hilo interno (útil en plan gratuito de Render)
    modo_demo_nube: bool = False                  # expone enlace de invitación en sala cuando no hay Mailpit
    pki_dir: str = str(Path(__file__).resolve().parents[4] / "infrastructure" / "local" / "pki")

    def dsn(self, login: str) -> str:
        return (f"host={self.pg_host} port={self.pg_port} dbname={self.pg_db} "
                f"user={login} password={self.pg_password} sslmode={self.pg_sslmode} "
                f"application_name=core-api-{login}")


@lru_cache
def config() -> Config:
    return Config()  # type: ignore[call-arg]
