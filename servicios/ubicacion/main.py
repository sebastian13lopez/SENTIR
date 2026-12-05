"""Servicio de Ubicación y Zonas: dueño de las coordenadas, las zonas y la regla de gravedad.

No consume otros servicios. Las rutas /interno no se publican en el gateway:
solo las alcanzan los demás servicios mediante bindings.
"""
from datetime import datetime

from fastapi import Depends, HTTPException, Query, Response
from pydantic import Field

from base import Modelo, Usuario, conexion, crear_app, errores, usuario_actual
from gravedad import (CRITERIOS, REGLA, evaluar_emergencia, evaluar_zona, motivo_corto,
                      porcentaje_recursos)

app = crear_app("ubicacion", "SENTIR - Servicio de Ubicación y Zonas",
                "Ubicación de las emergencias, zonas afectadas y criterio de gravedad.")


class Criterio(Modelo):
    nombre: str
    alta: str
    media: str
    baja: str


class Criterios(Modelo):
    criterios: list[Criterio]
    regla: str


class UbicacionEntrada(Modelo):
    direccion: str = Field("", max_length=150)
    latitud: float = Field(ge=-90, le=90)
    longitud: float = Field(ge=-180, le=180)


class ZonaInicial(Modelo):
    personas_afectadas: int = Field(0, ge=0)
    heridos: int = Field(0, ge=0)
    desaparecidos: int = Field(0, ge=0)
    fallecidos: int = Field(0, ge=0)


class UbicacionNueva(UbicacionEntrada):
    emergencia_id: int
    zona_inicial: ZonaInicial = ZonaInicial()


class Ubicacion(Modelo):
    emergencia_id: int
    direccion: str
    latitud: float
    longitud: float


class Zona(Modelo):
    id: int
    emergencia_id: int
    nombre: str
    latitud: float
    longitud: float
    gravedad: str
    motivo: str
    motivos: list[str]
    personas_afectadas: int
    heridos: int
    desaparecidos: int
    fallecidos: int
    viviendas_afectadas: int
    recursos_disponibles: int
    recursos_requeridos: int
    necesidades: list[str]
    actualizado: datetime


class Consolidado(Modelo):
    emergencia_id: int
    gravedad: str
    motivo: str
    motivos: list[str]
    zonas_afectadas: int
    personas_afectadas: int
    heridos: int
    desaparecidos: int
    fallecidos: int
    viviendas_afectadas: int
    recursos_disponibles: int
    recursos_requeridos: int
    porcentaje_recursos: int
    actualizado: datetime | None


def a_zona(fila: dict) -> Zona:
    nivel, motivos = evaluar_zona(fila)
    return Zona(**fila, gravedad=nivel, motivo=motivo_corto(nivel, motivos), motivos=motivos)


def consultar_zonas(con, ids: list[int] | None) -> list[dict]:
    if ids is None:
        return con.execute("select * from ubicacion.zonas order by id").fetchall()
    return con.execute("select * from ubicacion.zonas where emergencia_id = any(%s) order by id",
                       (ids,)).fetchall()


# ---------------- Público ----------------

@app.get("/gravedad/criterios", response_model=Criterios, tags=["Gravedad"],
         summary="Criterio de gravedad (no requiere token)")
def criterios():
    return {"criterios": CRITERIOS, "regla": REGLA}


# ---------------- Interno: ubicaciones ----------------

@app.post("/interno/ubicaciones", status_code=201, response_model=Ubicacion, tags=["Interno"],
          responses=errores(401, 503))
def crear_ubicacion(datos: UbicacionNueva, usuario: Usuario = Depends(usuario_actual)):
    """Guarda la ubicación y deja el punto reportado como primera zona afectada."""
    z = datos.zona_inicial
    with conexion() as con:
        fila = con.execute(
            "insert into ubicacion.ubicaciones (emergencia_id, direccion, latitud, longitud) "
            "values (%s, %s, %s, %s) returning *",
            (datos.emergencia_id, datos.direccion, datos.latitud, datos.longitud)).fetchone()
        con.execute(
            "insert into ubicacion.zonas (emergencia_id, nombre, latitud, longitud, "
            "personas_afectadas, heridos, desaparecidos, fallecidos) "
            "values (%s, %s, %s, %s, %s, %s, %s, %s)",
            (datos.emergencia_id, datos.direccion or "Punto del reporte", datos.latitud,
             datos.longitud, z.personas_afectadas, z.heridos, z.desaparecidos, z.fallecidos))
    return fila


@app.get("/interno/ubicaciones/{emergencia_id}", response_model=Ubicacion, tags=["Interno"],
         responses=errores(401, 404, 503))
def ver_ubicacion(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        fila = con.execute("select * from ubicacion.ubicaciones where emergencia_id = %s",
                           (emergencia_id,)).fetchone()
    if not fila:
        raise HTTPException(404, "La emergencia no tiene ubicación registrada")
    return fila


@app.put("/interno/ubicaciones/{emergencia_id}", response_model=Ubicacion, tags=["Interno"],
         responses=errores(401, 503))
def guardar_ubicacion(emergencia_id: int, datos: UbicacionEntrada,
                      usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        return con.execute(
            "insert into ubicacion.ubicaciones (emergencia_id, direccion, latitud, longitud) "
            "values (%s, %s, %s, %s) on conflict (emergencia_id) do update set "
            "direccion = excluded.direccion, latitud = excluded.latitud, "
            "longitud = excluded.longitud returning *",
            (emergencia_id, datos.direccion, datos.latitud, datos.longitud)).fetchone()


@app.delete("/interno/ubicaciones/{emergencia_id}", status_code=204, tags=["Interno"],
            responses=errores(401, 503))
def borrar_ubicacion(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:  # las zonas se borran en cascada
        con.execute("delete from ubicacion.ubicaciones where emergencia_id = %s", (emergencia_id,))
    return Response(status_code=204)


# ---------------- Interno: zonas y totales ----------------

@app.get("/interno/zonas", response_model=list[Zona], tags=["Interno"], responses=errores(401, 503))
def listar_zonas(emergenciaIds: list[int] | None = Query(None),
                 usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        return [a_zona(f) for f in consultar_zonas(con, emergenciaIds)]


@app.get("/interno/zonas/{zona_id}", response_model=Zona, tags=["Interno"],
         responses=errores(401, 404, 503))
def ver_zona(zona_id: int, usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        fila = con.execute("select * from ubicacion.zonas where id = %s", (zona_id,)).fetchone()
    if not fila:
        raise HTTPException(404, "La zona no existe")
    return a_zona(fila)


@app.get("/interno/consolidado", response_model=list[Consolidado], tags=["Interno"],
         summary="Totales y gravedad por emergencia", responses=errores(401, 503))
def consolidado(emergenciaIds: list[int] = Query(...), usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        filas = consultar_zonas(con, emergenciaIds)
    resultado = []
    for eid in emergenciaIds:
        zonas = [f for f in filas if f["emergencia_id"] == eid]
        nivel, motivos = evaluar_emergencia(zonas)
        total = {c: sum(z[c] for z in zonas) for c in
                 ("personas_afectadas", "heridos", "desaparecidos", "fallecidos",
                  "viviendas_afectadas", "recursos_disponibles", "recursos_requeridos")}
        resultado.append(Consolidado(
            emergencia_id=eid, gravedad=nivel, motivo=motivo_corto(nivel, motivos), motivos=motivos,
            zonas_afectadas=len(zonas), **total,
            porcentaje_recursos=porcentaje_recursos(total["recursos_disponibles"],
                                                    total["recursos_requeridos"]),
            actualizado=max((z["actualizado"] for z in zonas), default=None)))
    return resultado
