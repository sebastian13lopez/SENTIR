"""Pruebas de extremo a extremo contra la pasarela local o contra Vercel.

    python pruebas/probar_api.py                          # http://localhost:8000
    python pruebas/probar_api.py https://mi-api.vercel.app

Crea una emergencia de prueba y la elimina al final. El reporte generado queda
en el historial, porque los reportes son inmutables.
"""
import os
import re
import sys
from pathlib import Path

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
CORREO = os.getenv("SENTIR_CORREO", "gestion.riesgo@ocana.gov.co")
CLAVE = os.getenv("SENTIR_CLAVE", "sentir2026")  # usuario de prueba de sql/supabase.sql

# Campos de cada clase de Modelos.kt de la app móvil
CONTRATO = {
    "LoginRespuesta": "token nombre entidad",
    "Inicio": "nombre entidad emergenciasActivas reportesGenerados",
    "EmergenciaItem": "id nombre tipo descripcion municipio fechaInicio gravedad motivo "
                      "zonasAfectadas personasAfectadas",
    "Resumen": "id nombre tipo fechaInicio gravedad motivos zonasAfectadas zonasMonitoreadas "
               "personasAfectadas personasRegistradas recursosDisponibles recursosRequeridos "
               "porcentajeRecursos actualizado",
    "ZonaItem": "id emergenciaId emergencia nombre latitud longitud gravedad motivo personasAfectadas",
    "ZonaDetalle": "id emergenciaId emergencia nombre latitud longitud gravedad motivos "
                   "personasAfectadas heridos desaparecidos fallecidos viviendasAfectadas "
                   "recursosDisponibles recursosRequeridos necesidades actualizado",
    "Criterio": "nombre alta media baja",
    "Criterios": "criterios regla",
    "ReporteItem": "id emergenciaId nombre tipo formato fecha",
    "Ubicacion": "latitud longitud direccion municipio",
    "UbicacionEmergencia": "idEmergencia nombre tipo gravedad fechaInicio ubicacion zonas",
    "EmergenciaEntrada": "nombre tipo descripcion municipio direccion latitud longitud "
                         "personasAfectadas heridos desaparecidos fallecidos",
    "ReporteEntrada": "emergenciaId tipo formato incluirZonas",
    "LoginEntrada": "correo clave",
}
CONTRATO = {k: set(v.split()) for k, v in CONTRATO.items()}

NUEVA = {"nombre": "Vendaval barrio Santa Clara", "tipo": "otro",
         "descripcion": "Techos levantados por el viento", "municipio": "Ocaña",
         "direccion": "Barrio Santa Clara", "latitud": 8.2420, "longitud": -73.3590,
         "personasAfectadas": 35, "heridos": 2, "desaparecidos": 0, "fallecidos": 0}

fallos = []
total = 0
http = httpx.Client(base_url=BASE, timeout=60)


def comprobar(nombre, condicion, detalle=""):
    global total
    total += 1
    print(("  OK     " if condicion else "  FALLA  ") + nombre + ("" if condicion else f"  -> {detalle}"))
    if not condicion:
        fallos.append(nombre)


def pedir(metodo, ruta, esperado, **kw):
    r = http.request(metodo, ruta, **kw)
    comprobar(f"{metodo} {ruta} -> {esperado}", r.status_code == esperado,
              f"{r.status_code} {r.text[:300]}")
    es_json = r.headers.get("content-type", "").startswith("application/json")
    return r.json() if es_json else r


def campos(nombre, dato):
    comprobar(f"campos de {nombre}", isinstance(dato, dict) and set(dato) == CONTRATO[nombre],
              sorted(set(dato) ^ CONTRATO[nombre]) if isinstance(dato, dict) else dato)


def contrato_igual_a_la_app():
    """Si está el código de la app, verifica que CONTRATO coincida con Modelos.kt."""
    modelos = (Path(__file__).resolve().parents[2] / "SENTIR_Autoridad/sentir-app/app/src/main/java"
               / "com/ufpso/sentir/datos/Modelos.kt")
    if not modelos.exists():
        print("  (Modelos.kt no está disponible: se usa la copia del contrato)")
        return
    texto = modelos.read_text(encoding="utf-8")
    app = {n: set(re.findall(r"val (\w+):", cuerpo))
           for n, cuerpo in re.findall(r"data class (\w+)\(((?:[^()]|\([^()]*\))*)\)", texto)}
    comprobar("el contrato coincide con Modelos.kt", app == CONTRATO,
              {n for n in set(app) | set(CONTRATO) if app.get(n) != CONTRATO.get(n)})


print(f"\nProbando {BASE}\n\n[Contrato]")
contrato_igual_a_la_app()

print("\n[Salud y documentación]")
for s in ("identidad", "ubicacion", "emergencias", "analisis", "reportes"):
    pedir("GET", f"/salud/{s}", 200)
    pedir("GET", f"/openapi/{s}.json", 200)
pedir("GET", "/docs", 200)

print("\n[Identidad]")
pedir("POST", "/auth/login", 401, json={"correo": CORREO, "clave": "incorrecta"})
sesion = pedir("POST", "/auth/login", 200, json={"correo": CORREO, "clave": CLAVE})
campos("LoginRespuesta", sesion)
pedir("GET", "/emergencias", 401)
pedir("GET", "/emergencias", 401, headers={"Authorization": "Bearer falso"})
http.headers["Authorization"] = f"Bearer {sesion['token']}"

print("\n[Gravedad e inicio]")
criterios = pedir("GET", "/gravedad/criterios", 200)
campos("Criterios", criterios)
campos("Criterio", criterios["criterios"][0])
antes = pedir("GET", "/inicio", 200)
campos("Inicio", antes)

print("\n[Emergencias: listado]")
lista = pedir("GET", "/emergencias", 200)
campos("EmergenciaItem", lista[0])
orden = [{"alta": 3, "media": 2, "baja": 1}[e["gravedad"]] for e in lista]
comprobar("ordenadas de más a menos grave", orden == sorted(orden, reverse=True), orden)
comprobar("fecha con formato de la app", bool(re.match(r"^\d{1,2} [a-z]{3}\. \d{4}$", lista[0]["fechaInicio"])),
          lista[0]["fechaInicio"])
filtrada = pedir("GET", "/emergencias", 200, params={"gravedad": "alta"})
comprobar("filtro por gravedad", all(e["gravedad"] == "alta" for e in filtrada))
buscada = pedir("GET", "/emergencias", 200, params={"buscar": "tejo"})
comprobar("búsqueda por nombre", [e["nombre"] for e in buscada] == ["Inundación Río Tejo"], buscada)

print("\n[CRUD: crear]")
nueva = pedir("POST", "/emergencias", 201, json=NUEVA)
campos("EmergenciaItem", nueva)
eid = nueva["id"]
comprobar("gravedad calculada = media", nueva["gravedad"] == "media", nueva["gravedad"])
pedir("POST", "/emergencias", 422, json={**NUEVA, "tipo": "terremoto"})
pedir("POST", "/emergencias", 422, json={**NUEVA, "nombre": "   "})
pedir("POST", "/emergencias", 422, json={**NUEVA, "latitud": 200})
pedir("POST", "/emergencias", 422, json={**NUEVA, "heridos": -1})

print("\n[CRUD: leer]")
detalle = pedir("GET", f"/emergencias/{eid}", 200)
comprobar("detalle incluye activa", detalle.get("activa") is True, detalle)
ubic = pedir("GET", f"/emergencias/{eid}/ubicacion", 200)
campos("UbicacionEmergencia", ubic)
campos("Ubicacion", ubic["ubicacion"])
campos("ZonaItem", ubic["zonas"][0])
resumen = pedir("GET", f"/emergencias/{eid}/resumen", 200)
campos("Resumen", resumen)
comprobar("hora del consolidado HH:MM", bool(re.match(r"^\d\d:\d\d$", resumen["actualizado"])))
zonas = pedir("GET", "/zonas", 200, params={"emergenciaId": eid})
campos("ZonaItem", zonas[0])
zona = pedir("GET", f"/zonas/{zonas[0]['id']}", 200)
campos("ZonaDetalle", zona)
todas = pedir("GET", "/zonas", 200)
comprobar("el mapa general excluye emergencias cerradas",
          all(z["emergencia"] != "Sismo Zona Norte" for z in todas))
pedir("GET", "/emergencias/999999", 404)
pedir("GET", "/emergencias/999999/ubicacion", 404)
pedir("GET", "/emergencias/999999/resumen", 404)
pedir("GET", "/zonas/999999", 404)

print("\n[CRUD: actualizar]")
cambiada = pedir("PATCH", f"/emergencias/{eid}", 200, json={"descripcion": "Actualizada", "latitud": 8.25})
comprobar("PATCH cambia solo lo enviado",
          cambiada["descripcion"] == "Actualizada" and cambiada["nombre"] == NUEVA["nombre"], cambiada)
punto = pedir("GET", f"/emergencias/{eid}/ubicacion", 200)["ubicacion"]
comprobar("PATCH llega al servicio de Ubicación",
          punto["latitud"] == 8.25 and punto["longitud"] == NUEVA["longitud"], punto)
reemplazo = {k: NUEVA[k] for k in ("tipo", "descripcion", "municipio", "direccion", "latitud", "longitud")}
puesta = pedir("PUT", f"/emergencias/{eid}", 200, json={**reemplazo, "nombre": "Vendaval corregido", "activa": True})
comprobar("PUT reemplaza", puesta["nombre"] == "Vendaval corregido", puesta)
pedir("PUT", f"/emergencias/{eid}", 422, json={"nombre": "incompleto"})
pedir("PATCH", "/emergencias/999999", 404, json={"activa": False})

print("\n[Reportes]")
pedido = {"emergenciaId": eid, "tipo": "Reporte de situación actual", "formato": "PDF", "incluirZonas": True}
pdf = pedir("POST", "/reportes", 201, json=pedido)
campos("ReporteItem", pdf)
comprobar("fecha del reporte con hora", bool(re.match(r"^\d{1,2} [a-z]{3}\. \d{4}, \d\d:\d\d$", pdf["fecha"])), pdf["fecha"])
archivo = pedir("GET", f"/reportes/{pdf['id']}/archivo", 200)
comprobar("el archivo es un PDF", getattr(archivo, "content", b"")[:4] == b"%PDF")
csv_ = pedir("POST", "/reportes", 201, json={**pedido, "formato": "CSV", "incluirZonas": False})
archivo = pedir("GET", f"/reportes/{csv_['id']}/archivo", 200)
comprobar("el archivo es un CSV", "Emergencia;Zona" in getattr(archivo, "text", ""))
historial = pedir("GET", "/reportes", 200, params={"emergenciaId": eid})
comprobar("historial de la emergencia", len(historial) == 2, historial)
despues = pedir("GET", "/inicio", 200)
comprobar("inicio cuenta reportes y emergencias",
          despues["reportesGenerados"] == antes["reportesGenerados"] + 2
          and despues["emergenciasActivas"] == antes["emergenciasActivas"] + 1, (antes, despues))
pedir("POST", "/reportes", 404, json={**pedido, "emergenciaId": 999999})
pedir("POST", "/reportes", 422, json={**pedido, "formato": "DOC"})
pedir("GET", "/reportes/999999/archivo", 404)

print("\n[CRUD: cerrar y eliminar]")
pedir("PATCH", f"/emergencias/{eid}", 200, json={"activa": False})
comprobar("cerrada no aparece en la lista", eid not in [e["id"] for e in pedir("GET", "/emergencias", 200)])
pedir("DELETE", f"/emergencias/{eid}", 204)
pedir("GET", f"/emergencias/{eid}", 404)
pedir("DELETE", f"/emergencias/{eid}", 404)
pedir("GET", f"/reportes/{pdf['id']}/archivo", 200)  # el historial se conserva

print("\n[Seguridad y CORS]")
pedir("GET", "/interno/zonas", 404)
pedir("GET", "/interno/emergencias", 404)
r = http.options("/emergencias", headers={"Origin": "https://ejemplo.test",
                                          "Access-Control-Request-Method": "POST"})
comprobar("CORS habilitado", r.headers.get("access-control-allow-origin") == "*", dict(r.headers))

print(f"\n{total - len(fallos)} de {total} comprobaciones correctas")
sys.exit(1 if fallos else 0)
