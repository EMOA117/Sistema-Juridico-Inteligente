"""Repositorio de objetos (S3 o PostgreSQL WORM para despliegue en nube gratuita)."""
import hashlib
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError

from compartido.bd import RolBD, transaccion
from compartido.config import config


@lru_cache
def _s3():
    c = config()
    cliente = boto3.client("s3", endpoint_url=c.s3_url, aws_access_key_id=c.s3_access_key,
                           aws_secret_access_key=c.s3_secret_key, region_name="us-east-1")
    for bucket, bloqueo in ((c.bucket_documentos, True), (c.bucket_trabajo, False)):
        try:
            cliente.head_bucket(Bucket=bucket)
        except ClientError:
            cliente.create_bucket(Bucket=bucket, ObjectLockEnabledForBucket=bloqueo)
    return cliente


def _usar_pg() -> bool:
    return config().almacen_modo.lower() == "postgres"


def sha256(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def guardar_inmutable(clave: str, datos: bytes, tipo: str = "application/pdf") -> str:
    """Escribe una sola vez; nadie puede sobrescribir ni borrar la versión antes de que venza la retención."""
    c = config()
    retener_hasta = datetime.now(timezone.utc) + timedelta(days=c.retencion_dias)
    if _usar_pg():
        version = uuid4().hex
        with transaccion(RolBD.AUTH, None) as conn:
            conn.execute(
                "INSERT INTO nucleo_comun.objeto_almacen (bucket, clave, version_id, tipo_contenido, datos, bloqueo_worm, retener_hasta)"
                " VALUES (%s,%s,%s,%s,%s,true,%s)",
                (c.bucket_documentos, clave, version, tipo, datos, retener_hasta),
            )
        return version
    r = _s3().put_object(Bucket=c.bucket_documentos, Key=clave, Body=datos, ContentType=tipo,
                         ObjectLockMode="COMPLIANCE", ObjectLockRetainUntilDate=retener_hasta)
    return r.get("VersionId", "")


def guardar_trabajo(clave: str, datos: bytes) -> None:
    c = config()
    if _usar_pg():
        with transaccion(RolBD.AUTH, None) as conn:
            conn.execute(
                "INSERT INTO nucleo_comun.objeto_almacen (bucket, clave, version_id, tipo_contenido, datos, bloqueo_worm)"
                " VALUES (%s,%s,'actual','application/pdf',%s,false)"
                " ON CONFLICT (bucket, clave, version_id) DO UPDATE SET datos=EXCLUDED.datos, creado_en=now()",
                (c.bucket_trabajo, clave, datos),
            )
        return
    _s3().put_object(Bucket=c.bucket_trabajo, Key=clave, Body=datos, ContentType="application/pdf")


def leer(clave: str, *, trabajo: bool = False, version: str | None = None) -> bytes:
    c = config()
    bucket = c.bucket_trabajo if trabajo else c.bucket_documentos
    if _usar_pg():
        with transaccion(RolBD.AUTH, None) as conn:
            if version:
                fila = conn.execute(
                    "SELECT datos FROM nucleo_comun.objeto_almacen WHERE bucket=%s AND clave=%s AND version_id=%s",
                    (bucket, clave, version),
                ).fetchone()
            else:
                fila = conn.execute(
                    "SELECT datos FROM nucleo_comun.objeto_almacen WHERE bucket=%s AND clave=%s ORDER BY creado_en DESC LIMIT 1",
                    (bucket, clave),
                ).fetchone()
        if not fila:
            raise FileNotFoundError(f"Objeto no encontrado: {bucket}/{clave}")
        return bytes(fila["datos"])
    extra = {"VersionId": version} if version else {}
    return _s3().get_object(Bucket=bucket, Key=clave, **extra)["Body"].read()


def borrar_inmutable(clave: str, version: str) -> None:
    """Solo para comprobar en pruebas que la retención lo impide."""
    c = config()
    if _usar_pg():
        with transaccion(RolBD.AUTH, None) as conn:
            conn.execute(
                "DELETE FROM nucleo_comun.objeto_almacen WHERE bucket=%s AND clave=%s AND version_id=%s",
                (c.bucket_documentos, clave, version),
            )
        return
    _s3().delete_object(Bucket=c.bucket_documentos, Key=clave, VersionId=version)
