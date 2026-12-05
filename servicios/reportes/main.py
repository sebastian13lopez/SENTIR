"""Servicio de Reportes: genera reportes de situación inmutables.

Consume Emergencias (EMERGENCIAS_URL) y Ubicación y Zonas (UBICACION_URL).
"""
from typing import Literal

from fastapi import Depends, HTTPException, Response
from psycopg.types.json import Jsonb
from pydantic import Field, field_validator

from archivos import crear_csv, crear_pdf
from base import (Modelo, Usuario, ahora, conexion, crear_app, errores, fecha_texto, llamar,
                  usuario_actual)

app = crear_app("reportes", "SENTIR - Servicio de Reportes",
                "Generación, historial y descarga de reportes de situación.")


class ReporteEntrada(Modelo):
    emergencia_id: int
    tipo: str = Field("Reporte de situación actual", min_length=1, max_length=60)
    formato: Literal["PDF", "CSV"] = "PDF"
    incluir_zonas: bool = True

    @field_validator("formato", mode="before")
    @classmethod
    def mayusculas(cls, v):
        return v.upper() if isinstance(v, str) else v


class ReporteItem(Modelo):
    id: int
    emergencia_id: int
    nombre: str
    tipo: str
    formato: str
    fecha: str


class Conteo(Modelo):
    total: int


def a_item(f: dict) -> ReporteItem:
    return ReporteItem(id=f["id"], emergencia_id=f["emergencia_id"],
                       nombre=f"Reporte - {f['nombre_emergencia']}", tipo=f["tipo"],
                       formato=f["formato"], fecha=fecha_texto(f["fecha"], con_hora=True))


@app.post("/reportes", status_code=201, response_model=ReporteItem, tags=["Reportes"],
          summary="Generar un reporte de situación", responses=errores(401, 404, 503))
def generar(datos: ReporteEntrada, usuario: Usuario = Depends(usuario_actual)):
    eid = datos.emergencia_id
    e = llamar("EMERGENCIAS_URL", "GET", f"/interno/emergencias/{eid}", usuario)
    t = llamar("UBICACION_URL", "GET", "/interno/consolidado", usuario,
               params={"emergenciaIds": [eid]})[0]
    zonas = []
    if datos.incluir_zonas:
        zonas = llamar("UBICACION_URL", "GET", "/interno/zonas", usuario,
                       params={"emergenciaIds": [eid]})
    momento = ahora()
    contenido = {
        **t, "tipo": datos.tipo, "emergencia": e["nombre"], "municipio": e["municipio"],
        "autor": usuario.nombre, "entidad": usuario.entidad,
        "fecha": fecha_texto(momento, con_hora=True),
        "zonasMonitoreadas": max(e["zonasMonitoreadas"], t["zonasAfectadas"]),
        "personasRegistradas": max(e["personasRegistradas"], t["personasAfectadas"]),
        "zonas": zonas,
    }
    with conexion() as con:
        fila = con.execute(
            "insert into reportes.reportes (emergencia_id, nombre_emergencia, usuario_id, tipo, "
            "formato, incluir_zonas, fecha, contenido) values (%s,%s,%s,%s,%s,%s,%s,%s) returning *",
            (eid, e["nombre"], usuario.id, datos.tipo, datos.formato, datos.incluir_zonas,
             momento, Jsonb(contenido))).fetchone()
    return a_item(fila)


@app.get("/reportes", response_model=list[ReporteItem], tags=["Reportes"],
         summary="Reportes anteriores", responses=errores(401, 503))
def listar(emergenciaId: int | None = None, usuario: Usuario = Depends(usuario_actual)):
    sql, valores = "select * from reportes.reportes", []
    if emergenciaId:
        sql += " where emergencia_id = %s"
        valores.append(emergenciaId)
    with conexion() as con:
        return [a_item(f) for f in con.execute(sql + " order by fecha desc, id desc", valores)]


@app.get("/reportes/{reporte_id}/archivo", tags=["Reportes"], summary="Descargar el archivo",
         response_class=Response,
         responses={200: {"content": {"application/pdf": {}, "text/csv": {}}}, **errores(401, 404, 503)})
def descargar(reporte_id: int, usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        f = con.execute("select * from reportes.reportes where id = %s", (reporte_id,)).fetchone()
    if not f:
        raise HTTPException(404, "El reporte no existe")
    es_pdf = f["formato"] == "PDF"
    cuerpo = (crear_pdf if es_pdf else crear_csv)(f["contenido"])
    nombre = f"reporte_sentir_{f['id']}.{f['formato'].lower()}"
    return Response(cuerpo, media_type="application/pdf" if es_pdf else "text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{nombre}"'})


@app.get("/interno/reportes/conteo", response_model=Conteo, tags=["Interno"],
         responses=errores(401, 503))
def conteo(usuario: Usuario = Depends(usuario_actual)):
    with conexion() as con:
        return con.execute("select count(*)::int as total from reportes.reportes").fetchone()
