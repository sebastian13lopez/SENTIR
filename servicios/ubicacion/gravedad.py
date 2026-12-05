"""Regla de gravedad de una zona y de una emergencia.

Criterio definido por el equipo de Tópicos para la app (documento técnico de SENTIR Autoridad):
    Personas afectadas                  alta > 100      media 21-100     baja <= 20
    Heridos/desaparecidos/fallecidos    desap. o muertos  solo heridos   ninguno
    Recursos cubiertos                  alta < 50 %     media 50-80 %    baja > 80 %
La zona toma el nivel más alto de los tres; la emergencia, el de su zona más grave.
"""
from base import NIVELES

CRITERIOS = [
    {"nombre": "Personas afectadas", "alta": "Más de 100", "media": "De 21 a 100", "baja": "20 o menos"},
    {"nombre": "Heridos, desaparecidos o fallecidos", "alta": "Hay desaparecidos o fallecidos",
     "media": "Solo hay heridos", "baja": "Ninguno"},
    {"nombre": "Recursos cubiertos", "alta": "Menos del 50 %", "media": "Del 50 % al 80 %",
     "baja": "Más del 80 %"},
]
REGLA = "La zona toma el nivel más alto que cumpla en cualquiera de los criterios."


def porcentaje_recursos(disponibles: int, requeridos: int) -> int:
    if not requeridos:
        return 100
    return min(100, round(disponibles * 100 / requeridos))


def evaluar_zona(z: dict) -> tuple[str, list[str]]:
    """Devuelve (nivel, motivos que llevaron a ese nivel)."""
    revisiones = []
    personas = z["personas_afectadas"]
    if personas > 100:
        revisiones.append(("alta", f"{personas} personas afectadas (más de 100)"))
    elif personas > 20:
        revisiones.append(("media", f"{personas} personas afectadas (entre 21 y 100)"))
    else:
        revisiones.append(("baja", f"{personas} personas afectadas (20 o menos)"))

    if z["desaparecidos"] or z["fallecidos"]:
        partes = []
        if z["desaparecidos"]:
            partes.append(f"{z['desaparecidos']} personas desaparecidas")
        if z["fallecidos"]:
            partes.append(f"{z['fallecidos']} personas fallecidas")
        revisiones.append(("alta", " y ".join(partes)))
    elif z["heridos"]:
        revisiones.append(("media", f"{z['heridos']} personas heridas"))
    else:
        revisiones.append(("baja", "No hay heridos, desaparecidos ni fallecidos"))

    pct = porcentaje_recursos(z["recursos_disponibles"], z["recursos_requeridos"])
    if pct < 50:
        revisiones.append(("alta", f"Solo el {pct} % de los recursos cubiertos"))
    elif pct <= 80:
        revisiones.append(("media", f"{pct} % de los recursos cubiertos"))
    else:
        revisiones.append(("baja", f"{pct} % de los recursos cubiertos"))

    nivel = max((n for n, _ in revisiones), key=NIVELES.get)
    return nivel, [texto for n, texto in revisiones if n == nivel]


def evaluar_emergencia(zonas: list[dict]) -> tuple[str, list[str]]:
    if not zonas:
        return "baja", ["Todavía no hay zonas afectadas registradas"]
    evaluadas = [(z, *evaluar_zona(z)) for z in zonas]
    peor, nivel, motivos = max(evaluadas, key=lambda e: NIVELES[e[1]])
    return nivel, [f"La zona más grave es {peor['nombre']}", *motivos]


def motivo_corto(nivel: str, motivos: list[str]) -> str:
    if nivel == "baja":
        return "Baja: pocos afectados y recursos cubiertos"
    razon = next((m for m in motivos if not m.startswith("La zona")), motivos[0])
    return f"{nivel.capitalize()} porque: {razon[0].lower()}{razon[1:]}"
