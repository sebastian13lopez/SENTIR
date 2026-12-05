"""Código compartido por los servicios SENTIR.

FUENTE ÚNICA: comun/base.py. Cada servicio lleva una copia (servicios/<nombre>/base.py)
para poder desplegarse solo. Después de editar este archivo ejecute:
    python herramientas/sincronizar_comun.py
"""
import os
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import httpx
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

TIPOS = ("inundacion", "deslizamiento", "incendio", "huracan", "sismo", "otro")
NIVELES = {"baja": 1, "media": 2, "alta": 3}


def variable(nombre: str) -> str:
    valor = os.getenv(nombre)
    if not valor:
        raise HTTPException(500, f"Falta configurar la variable de entorno {nombre}")
    return valor


# ---------------- Contratos JSON ----------------

class Modelo(BaseModel):
    """Atributos en snake_case en Python y camelCase en el JSON."""
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class Error(BaseModel):
    detail: str


def errores(*codigos: int) -> dict:
    textos = {401: "Token ausente o no válido", 404: "El recurso no existe",
              503: "Un servicio del que se depende no está disponible"}
    return {c: {"model": Error, "description": textos.get(c, "Error")} for c in codigos}


# ---------------- Aplicación ----------------

def crear_app(servicio: str, titulo: str, descripcion: str) -> FastAPI:
    app = FastAPI(
        title=titulo, description=descripcion, version="1.0.0",
        docs_url=f"/docs/{servicio}", openapi_url=f"/openapi/{servicio}.json",
        redoc_url=None,
    )
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                       allow_headers=["*"])

    @app.get(f"/salud/{servicio}", tags=["Salud"], summary="Estado del servicio")
    def salud():
        return {"servicio": servicio, "estado": "ok"}

    return app


# ---------------- Base de datos ----------------

@contextmanager
def conexion():
    """Una conexión por operación: es lo adecuado en funciones serverless.
    prepare_threshold=None permite usar el pooler de Supabase en modo transacción.
    """
    import psycopg
    from psycopg.rows import dict_row

    url = variable("DATABASE_URL")
    try:
        con = psycopg.connect(url, row_factory=dict_row, prepare_threshold=None,
                              connect_timeout=10)
    except psycopg.OperationalError:
        raise HTTPException(503, "No fue posible conectar con la base de datos")
    with con:  # confirma al salir bien, revierte si hay error
        yield con


# ---------------- Seguridad (JWT) ----------------

esquema_bearer = HTTPBearer(auto_error=False)


class Usuario(BaseModel):
    id: int
    nombre: str
    entidad: str
    rol: str
    token: str


def usuario_actual(credencial: HTTPAuthorizationCredentials | None = Depends(esquema_bearer)) -> Usuario:
    """Cada servicio valida el token por sí mismo, sin llamar a Identidad."""
    if credencial is None:
        raise HTTPException(401, "Debes iniciar sesión")
    try:
        datos = jwt.decode(credencial.credentials, variable("JWT_SECRET"), algorithms=["HS256"],
                           options={"require": ["exp", "sub"]})
        usuario = Usuario(id=int(datos["sub"]), nombre=datos["nombre"], entidad=datos["entidad"],
                          rol=datos["rol"], token=credencial.credentials)
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "La sesión no es válida, vuelve a ingresar")
    if usuario.rol != "autoridad":
        raise HTTPException(403, "Tu rol no tiene acceso a este módulo")
    return usuario


# ---------------- Comunicación entre servicios ----------------

def llamar(variable_url: str, metodo: str, ruta: str, usuario: Usuario, **opciones):
    """Llamada HTTP/JSON a otro servicio. La URL base llega por variable de entorno
    (en Vercel la inyecta el binding). Se reenvía el token del usuario.
    """
    base = variable(variable_url).rstrip("/")
    try:
        r = httpx.request(metodo, f"{base}{ruta}", timeout=15,
                          headers={"Authorization": f"Bearer {usuario.token}"}, **opciones)
    except httpx.HTTPError:
        raise HTTPException(503, "Un servicio interno no está disponible")
    if r.status_code in (401, 403, 404, 422):
        raise HTTPException(r.status_code, r.json().get("detail", "Error en un servicio interno"))
    if r.is_error:
        raise HTTPException(503, "Un servicio interno respondió con error")
    return r.json() if r.content else None


# ---------------- Fechas (la app las muestra tal cual) ----------------

COLOMBIA = timezone(timedelta(hours=-5))
MESES = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sep.", "oct.", "nov.", "dic."]


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def fecha_texto(f: datetime, con_hora: bool = False) -> str:
    """'20 sep. 2026' o '20 sep. 2026, 14:32', en hora de Colombia."""
    f = f.astimezone(COLOMBIA)
    texto = f"{f.day} {MESES[f.month - 1]} {f.year}"
    return f"{texto}, {f:%H:%M}" if con_hora else texto


def hora_texto(f: datetime) -> str:
    return f"{f.astimezone(COLOMBIA):%H:%M}"


def hace_cuanto(f: datetime) -> str:
    minutos = int((ahora() - f).total_seconds() // 60)
    if minutos < 1:
        return "Hace un momento"
    for limite, divisor, singular, plural in ((60, 1, "minuto", "minutos"),
                                              (1440, 60, "hora", "horas"),
                                              (None, 1440, "día", "días")):
        if limite is None or minutos < limite:
            n = minutos // divisor
            return f"Hace {n} {singular if n == 1 else plural}"
