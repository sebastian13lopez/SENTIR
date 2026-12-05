"""Servicio de Análisis de la Autoridad: servicio compuesto, sin tablas propias.

Consume Emergencias (EMERGENCIAS_URL), Ubicación y Zonas (UBICACION_URL)
y Reportes (REPORTES_URL).
"""
from datetime import datetime
from typing import Literal

from fastapi import Depends

from base import (NIVELES, Modelo, Usuario, ahora, crear_app, errores, fecha_texto, hace_cuanto,
                  hora_texto, llamar, usuario_actual)

app = crear_app("analisis", "SENTIR - Servicio de Análisis de la Autoridad",
                "Panel de inicio, consolidado por emergencia y consulta de zonas.")


class Inicio(Modelo):
    nombre: str
    entidad: str
    emergencias_activas: int
    reportes_generados: int


class Resumen(Modelo):
    id: int
    nombre: str
    tipo: str
    fecha_inicio: str
    gravedad: str
    motivos: list[str]
    zonas_afectadas: int
    zonas_monitoreadas: int
    personas_afectadas: int
    personas_registradas: int
    recursos_disponibles: int
    recursos_requeridos: int
    porcentaje_recursos: int
    actualizado: str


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


class ZonaDetalle(Modelo):
    id: int
    emergencia_id: int
    emergencia: str
    nombre: str
    latitud: float
    longitud: float
    gravedad: str
    motivos: list[str]
    personas_afectadas: int
    heridos: int
    desaparecidos: int
    fallecidos: int
    viviendas_afectadas: int
    recursos_disponibles: int
    recursos_requeridos: int
    necesidades: list[str]
    actualizado: str


@app.get("/inicio", response_model=Inicio, tags=["Análisis"], summary="Panel de inicio",
         responses=errores(401, 503))
def inicio(usuario: Usuario = Depends(usuario_actual)):
    activas = llamar("EMERGENCIAS_URL", "GET", "/interno/emergencias", usuario,
                     params={"soloActivas": True})
    reportes = llamar("REPORTES_URL", "GET", "/interno/reportes/conteo", usuario)
    return Inicio(nombre=usuario.nombre, entidad=usuario.entidad,
                  emergencias_activas=len(activas), reportes_generados=reportes["total"])


@app.get("/emergencias/{emergencia_id}/resumen", response_model=Resumen, tags=["Análisis"],
         summary="Panorama consolidado de una emergencia", responses=errores(401, 404, 503))
def resumen(emergencia_id: int, usuario: Usuario = Depends(usuario_actual)):
    e = llamar("EMERGENCIAS_URL", "GET", f"/interno/emergencias/{emergencia_id}", usuario)
    t = llamar("UBICACION_URL", "GET", "/interno/consolidado", usuario,
               params={"emergenciaIds": [emergencia_id]})[0]
    corte = datetime.fromisoformat(t["actualizado"]) if t["actualizado"] else ahora()
    return Resumen(
        id=e["id"], nombre=e["nombre"], tipo=e["tipo"],
        fecha_inicio=fecha_texto(datetime.fromisoformat(e["fechaInicio"])),
        gravedad=t["gravedad"], motivos=t["motivos"], zonas_afectadas=t["zonasAfectadas"],
        zonas_monitoreadas=max(e["zonasMonitoreadas"], t["zonasAfectadas"]),
        personas_afectadas=t["personasAfectadas"],
        personas_registradas=max(e["personasRegistradas"], t["personasAfectadas"]),
        recursos_disponibles=t["recursosDisponibles"], recursos_requeridos=t["recursosRequeridos"],
        porcentaje_recursos=t["porcentajeRecursos"], actualizado=hora_texto(corte))


@app.get("/zonas", response_model=list[ZonaItem], tags=["Zonas"],
         summary="Zonas de emergencias activas (lista y mapa)", responses=errores(401, 503))
def zonas(emergenciaId: int | None = None,
          gravedad: Literal["alta", "media", "baja"] | None = None,
          usuario: Usuario = Depends(usuario_actual)):
    activas = llamar("EMERGENCIAS_URL", "GET", "/interno/emergencias", usuario,
                     params={"soloActivas": True})
    nombres = {e["id"]: e["nombre"] for e in activas
               if emergenciaId is None or e["id"] == emergenciaId}
    if not nombres:
        return []
    lista = llamar("UBICACION_URL", "GET", "/interno/zonas", usuario,
                   params={"emergenciaIds": list(nombres)})
    lista = [z for z in lista if not gravedad or z["gravedad"] == gravedad]
    lista.sort(key=lambda z: (NIVELES[z["gravedad"]], z["personasAfectadas"]), reverse=True)
    return [ZonaItem.model_validate({**z, "emergencia": nombres[z["emergenciaId"]]}) for z in lista]


@app.get("/zonas/{zona_id}", response_model=ZonaDetalle, tags=["Zonas"], summary="Detalle de una zona",
         responses=errores(401, 404, 503))
def zona(zona_id: int, usuario: Usuario = Depends(usuario_actual)):
    z = llamar("UBICACION_URL", "GET", f"/interno/zonas/{zona_id}", usuario)
    e = llamar("EMERGENCIAS_URL", "GET", f"/interno/emergencias/{z['emergenciaId']}", usuario)
    return ZonaDetalle.model_validate({
        **z, "emergencia": e["nombre"],
        "actualizado": hace_cuanto(datetime.fromisoformat(z["actualizado"]))})
