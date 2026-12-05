"""Servicio de Identidad: autentica al funcionario y emite el token con su rol."""
from datetime import timedelta

import bcrypt
import jwt
from fastapi import HTTPException
from pydantic import Field

from base import Modelo, ahora, conexion, crear_app, errores, variable

app = crear_app("identidad", "SENTIR - Servicio de Identidad",
                "Autenticación de la autoridad y emisión de tokens JWT.")

DURACION = timedelta(hours=12)
HASH_FALSO = bcrypt.hashpw(b"-", bcrypt.gensalt(12))  # iguala el tiempo si el correo no existe


class LoginEntrada(Modelo):
    correo: str = Field(min_length=3, max_length=120)
    clave: str = Field(min_length=1, max_length=72)


class LoginRespuesta(Modelo):
    token: str
    nombre: str
    entidad: str


@app.post("/auth/login", response_model=LoginRespuesta, tags=["Identidad"],
          summary="Iniciar sesión", responses=errores(401, 503))
def login(datos: LoginEntrada):
    with conexion() as con:
        u = con.execute("select * from identidad.usuarios where correo = %s",
                        (datos.correo.strip().lower(),)).fetchone()
    clave = datos.clave.encode()[:72]
    correcta = bcrypt.checkpw(clave, u["clave_hash"].encode() if u else HASH_FALSO)
    if not u or not correcta:
        raise HTTPException(401, "Correo o contraseña incorrectos")
    token = jwt.encode(
        {"sub": str(u["id"]), "nombre": u["nombre"], "entidad": u["entidad"], "rol": u["rol"],
         "exp": ahora() + DURACION},
        variable("JWT_SECRET"), algorithm="HS256")
    return LoginRespuesta(token=token, nombre=u["nombre"], entidad=u["entidad"])
