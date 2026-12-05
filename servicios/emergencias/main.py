"""Servicio de Emergencias: ciclo de vida (CRUD) de las emergencias.

Consume el Servicio de Ubicación y Zonas (variable UBICACION_URL).
"""
from datetime import datetime
from typing import Literal

from fastapi import Depends, HTTPException, Query, Response
from pydantic import Field, field_validator

from base import (NIVELES, Modelo, Usuario, conexion, crear_app, errores, fecha_texto, llamar,
                  usuario_actual)

app = crear_app("emergencias", "SENTIR - Servicio de Emergencias",
                "Registro, consulta, actualización y eliminación de emergencias.")

Tipo = Literal["inundacion", "deslizamiento", "incendio", "huracan", "sismo", "otro"]
Gravedad = Literal["alta", "media", "baja"]


class _Texto(Modelo):
    @field_validator("nombre", "descripcion", "municipio", "direccion", check_fields=False, mode="before")
    @classmethod
    def recortar(cls, v):
        return v.strip() if isinstance(v, str) else v


class EmergenciaEntrada(_Texto):
    """Cuerpo del POST /emergencias, tal como lo envía la app."""
    nombre: str = Field(min_length=1, max_length=100)
    tipo: Tipo
    descripcion: str = Field("", max_length=300)
    municipio: str = Field("Ocaña", max_length=60)
    direccion: str = Field("", max_length=150)
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    personas_afectadas: int = Field(0, ge=0, le=999999)
    heridos: int = Field(0, ge=0, le=999999)
    desaparecidos: int = Field(0, ge=0, le=999999)
    fallecidos: int = Field(0, ge=0, le=999999)


class EmergenciaReemplazo(_Texto):
    """PUT: reemplaza todos los datos propios de la emergencia."""
    nombre: str = Field(min_length=1, max_length=100)
    tipo: Tipo
    descripcion: str = Field(max_length=300)
    municipio: str = Field(min_length=1, max_length=60)
    direccion: str = Field(max_length=150)
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)
    activa: bool


class EmergenciaCambios(_Texto):
    """PATCH: solo se cambian los campos enviados."""
    nombre: str | None = Field(None, min_length=1, max_length=100)
    tipo: Tipo | None = None
    descripcion: str | None = Field(None, max_length=300)
    municipio: str | None = Field(None, min_length=1, max_length=60)
    direccion: str | None = Field(None, max_length=150)
    latitud: float | None = Field(None, ge=-90, le=90)
    longitud: float | None = Field(None, ge=-180, le=180)
    activa: bool | None = None


class EmergenciaItem(Modelo):
    id: int
    nombre: str
    tipo: str
    descripcion: str
    municipio: str
    fecha_inicio: str
    gravedad: str
    motivo: str
    zonas_afectadas: int
    personas_afectadas: int


class EmergenciaDetalle(EmergenciaItem):
    activa: bool


class Ubicacion(Modelo):
    latitud: float
    longitud: float
    direccion: str
    municipio: str


class ZonaItem(Modelo):
    id: int
    emergencia_id: int
    emergencia: str
    nombre: str
    latitud: float
    longitud: float
    gravedad: str
    motivo: str
    personas_afectadas: int


class UbicacionEmergencia(Modelo):
    id_emergencia: int
    nombre: str
    tipo: str
    gravedad: str
    fecha_inicio: str
    ubicacion: Ubicacion
    zonas: list[ZonaItem]


class EmergenciaBasica(Modelo):
    id: int
    nombre: str
    tipo: str
    municipio: str
    fecha_inicio: datetime
    activa: bool
    zonas_monitoreadas: int
    personas_registradas: int


def buscar(emergencia_id: int) -> dict:
    with conexion() as con:
        fila = con.execute("select * from emergencias.emergencias where id = %s",
                           (emergencia_id,)).fetchone()
    if not fila:
        raise HTTPException(404, "La emergencia no existe")
    return fila


def con_totales(filas: list[dict], usuario: Usuario) -> list[EmergenciaDetalle]:
    """Compone cada emergencia con los totales de Ubicación y Zonas (una sola llamada)."""
    if not filas:
        return []
    totales = llamar("UBICACION_URL", "GET", "/interno/consolidado", usuario,
                     params={"emergenciaIds": [f["id"] for f in filas]})
    por_id = {t["emergenciaId"]: t for t in totales}
    return [EmergenciaDetalle(
        id=f["id"], nombre=f["nombre"], tipo=f["tipo"], descripcion=f["descripcion"],
        municipio=f["municipio"], fecha_inicio=fecha_texto(f["fecha_inicio"]), activa=f["activa"],
        gravedad=por_id[f["id"]]["gravedad"], motivo=por_id[f["id"]]["motivo"],
        zonas_afectadas=por_id[f["id"]]["zonasAfectadas"],
        personas_afectadas=por_id[f["id"]]["personasAfectadas"]) for f in filas]


# ---------------- Contrato de la app ----------------

@app.get("/emergencias", response_model=list[EmergenciaItem], tags=["Emergencias"],
         summary="Emergencias activas, las más graves primero", responses=errores(401, 503))
def listar(gravedad: Gravedad | None = None, buscar: str | None = Query(None, max_length=100),
           usuario: Usuario = Depends(usuario_actual)):
    sql, valores = "select * from emergencias.emergencias where activa", []
    if buscar:
        sql += " and strpos(lower(nombre), lower(%s)) > 0"
        valores.append(buscar)
    with conexion() as con:
        filas = con.execute(sql + " order by id", valores).fetchall()
    lista = [e for e in con_totales(filas, usuario) if not gravedad or e.gravedad == gravedad]
    lista.sort(key=lambda e: (NIVELES[e.gravedad], e.personas_afectadas), reverse=True)
    return lista


@app.post("/emergencias", status_code=201, response_model=EmergenciaItem, tags=["Emergencias"],
          summary="Registrar una emergencia", responses=errores(401, 503))
def registrar(datos: EmergenciaEntrada, usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        fila = con.execute(
            "insert into emergencias.emergencias "
            "(nombre, tipo, descripcion, municipio, zonas_monitoreadas, personas_registradas) "
            "values (%s, %s, %s, %s, 1, %s) returning *",
            (datos.nombre, datos.tipo, datos.descripcion, datos.municipio or "Ocaña",
             datos.personas_afectadas)).fetchone()
    try:
        llamar("UBICACION_URL", "POST", "/interno/ubicaciones", usuario, json={
            "emergenciaId": fila["id"], "direccion": datos.direccion,
            "latitud": datos.latitud, "longitud": datos.longitud,
            "zonaInicial": {"personasAfectadas": datos.personas_afectadas, "heridos": datos.heridos,
                            "desaparecidos": datos.desaparecidos, "fallecidos": datos.fallecidos}})
    except HTTPException:
        # compensación: no puede quedar una emergencia sin ubicación
        with conexion() as con:
            con.execute("delete from emergencias.emergencias where id = %s", (fila["id"],))
        raise
    return con_totales([fila], usuario)[0]


@app.get("/emergencias/{emergencia_id}/ubicacion", response_model=UbicacionEmergencia,
         tags=["Emergencias"], summary="Ubicación y zonas de una emergencia",
         responses=errores(401, 404, 503))
def ubicacion(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    e = buscar(emergencia_id)
    punto = llamar("UBICACION_URL", "GET", f"/interno/ubicaciones/{emergencia_id}", usuario)
    zonas = llamar("UBICACION_URL", "GET", "/interno/zonas", usuario,
                   params={"emergenciaIds": [emergencia_id]})
    zonas.sort(key=lambda z: (NIVELES[z["gravedad"]], z["personasAfectadas"]), reverse=True)
    detalle = con_totales([e], usuario)[0]
    return UbicacionEmergencia(
        id_emergencia=e["id"], nombre=e["nombre"], tipo=e["tipo"], gravedad=detalle.gravedad,
        fecha_inicio=detalle.fecha_inicio,
        ubicacion=Ubicacion(latitud=punto["latitud"], longitud=punto["longitud"],
                            direccion=punto["direccion"], municipio=e["municipio"]),
        zonas=[ZonaItem.model_validate({**z, "emergencia": e["nombre"]}) for z in zonas])


# ---------------- CRUD complementario ----------------

@app.get("/emergencias/{emergencia_id}", response_model=EmergenciaDetalle, tags=["Emergencias"],
         summary="Consultar una emergencia", responses=errores(401, 404, 503))
def ver(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    return con_totales([buscar(emergencia_id)], usuario)[0]


def aplicar(emergencia_id: int, cambios: dict, usuario: Usuario) -> EmergenciaDetalle:
    actual = buscar(emergencia_id)
    lugar = {k: cambios.pop(k) for k in ("direccion", "latitud", "longitud") if k in cambios}
    if lugar:
        if len(lugar) < 3:
            punto = llamar("UBICACION_URL", "GET", f"/interno/ubicaciones/{emergencia_id}", usuario)
            lugar = {**{k: punto[k] for k in ("direccion", "latitud", "longitud")}, **lugar}
        llamar("UBICACION_URL", "PUT", f"/interno/ubicaciones/{emergencia_id}", usuario, json=lugar)
    nuevo = {**actual, **cambios}
    with conexion() as con:
        fila = con.execute(
            "update emergencias.emergencias set nombre = %(nombre)s, tipo = %(tipo)s, "
            "descripcion = %(descripcion)s, municipio = %(municipio)s, activa = %(activa)s, "
            "actualizada_en = now() where id = %(id)s returning *", nuevo).fetchone()
    return con_totales([fila], usuario)[0]


@app.put("/emergencias/{emergencia_id}", response_model=EmergenciaDetalle, tags=["Emergencias"],
         summary="Reemplazar una emergencia", responses=errores(401, 404, 503))
def reemplazar(emergencia_id: int, datos: EmergenciaReemplazo,
               usuario: Usuario = Depends(usuario_actual)):
    return aplicar(emergencia_id, datos.model_dump(), usuario)


@app.patch("/emergencias/{emergencia_id}", response_model=EmergenciaDetalle, tags=["Emergencias"],
           summary="Modificar algunos campos (por ejemplo, cerrar con activa=false)",
           responses=errores(401, 404, 503))
def modificar(emergencia_id: int, datos: EmergenciaCambios,
              usuario: Usuario = Depends(usuario_actual)):
    return aplicar(emergencia_id, datos.model_dump(exclude_unset=True, exclude_none=True), usuario)


@app.delete("/emergencias/{emergencia_id}", status_code=204, tags=["Emergencias"],
            summary="Eliminar una emergencia con su ubicación y zonas",
            responses=errores(401, 404, 503))
def eliminar(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    buscar(emergencia_id)
    llamar("UBICACION_URL", "DELETE", f"/interno/ubicaciones/{emergencia_id}", usuario)
    with conexion() as con:
        con.execute("delete from emergencias.emergencias where id = %s", (emergencia_id,))
    return Response(status_code=204)


# ---------------- Interno ----------------

@app.get("/interno/emergencias", response_model=list[EmergenciaBasica], tags=["Interno"],
         responses=errores(401, 503))
def basicas(soloActivas: bool = False, usuario: Usuario = Depends(usuario_actual)):
    sql = "select * from emergencias.emergencias"
    if soloActivas:
        sql += " where activa"
    with conexion() as con:
        return con.execute(sql + " order by id").fetchall()


@app.get("/interno/emergencias/{emergencia_id}", response_model=EmergenciaBasica, tags=["Interno"],
         responses=errores(401, 404, 503))
def basica(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    return buscar(emergencia_id)
