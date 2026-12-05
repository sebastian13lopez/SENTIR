"""Construye el archivo PDF o CSV en memoria a partir del consolidado congelado.
No se escribe en disco: en Vercel el sistema de archivos no es persistente.
"""
import csv
import io

from fpdf import FPDF

LINEA = {"new_x": "LMARGIN", "new_y": "NEXT"}


def _latin(texto) -> str:
    """Las fuentes básicas del PDF solo admiten Latin-1."""
    return str(texto).encode("latin-1", "replace").decode("latin-1")


def crear_pdf(c: dict) -> bytes:
    pdf = FPDF()
    pdf.add_page()

    def titulo(texto, tamano=13):
        pdf.set_font("Helvetica", "B", tamano)
        pdf.multi_cell(0, 8, _latin(texto), **LINEA)
        pdf.set_font("Helvetica", "", 11)

    def linea(texto):
        pdf.multi_cell(0, 6, _latin(texto), **LINEA)

    titulo(f"SENTIR - {c['tipo']}", 16)
    linea(f"Emergencia: {c['emergencia']} ({c['municipio']})")
    linea(f"Generado por: {c['autor']} - {c['entidad']}")
    linea(f"Fecha de corte: {c['fecha']}")
    pdf.ln(4)
    titulo(f"Gravedad: {c['gravedad'].upper()}")
    for motivo in c["motivos"]:
        linea(f"  - {motivo}")
    pdf.ln(4)
    titulo("Resumen")
    linea(f"Zonas afectadas: {c['zonasAfectadas']} de {c['zonasMonitoreadas']}")
    linea(f"Personas afectadas: {c['personasAfectadas']} de {c['personasRegistradas']} registradas")
    linea(f"Heridos: {c['heridos']}   Desaparecidos: {c['desaparecidos']}   "
          f"Fallecidos: {c['fallecidos']}")
    linea(f"Viviendas afectadas: {c['viviendasAfectadas']}")
    linea(f"Recursos disponibles: {c['recursosDisponibles']} de {c['recursosRequeridos']} "
          f"({c['porcentajeRecursos']} %)")

    if c["zonas"]:
        pdf.ln(4)
        titulo("Detalle por zona")
        pdf.set_font("Helvetica", "", 9)
        with pdf.table(col_widths=(45, 22, 22, 28, 68), text_align="LEFT") as tabla:
            tabla.row(["Zona", "Gravedad", "Personas", "Recursos", "Necesidades"])
            for z in c["zonas"]:
                tabla.row([_latin(v) for v in (
                    z["nombre"], z["gravedad"].capitalize(), z["personasAfectadas"],
                    f"{z['recursosDisponibles']} de {z['recursosRequeridos']}",
                    ", ".join(z["necesidades"]) or "-")])
    return bytes(pdf.output())


def _celda(valor):
    """Evita que Excel interprete como fórmula un texto escrito por una persona."""
    if isinstance(valor, str) and valor.startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


def crear_csv(c: dict) -> bytes:
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";")
    w.writerow(["Emergencia", "Zona", "Gravedad", "Personas", "Heridos", "Desaparecidos",
                "Fallecidos", "Viviendas", "Recursos disponibles", "Recursos requeridos",
                "Necesidades"])
    if c["zonas"]:
        for z in c["zonas"]:
            w.writerow([_celda(v) for v in (
                c["emergencia"], z["nombre"], z["gravedad"], z["personasAfectadas"], z["heridos"],
                z["desaparecidos"], z["fallecidos"], z["viviendasAfectadas"],
                z["recursosDisponibles"], z["recursosRequeridos"], ", ".join(z["necesidades"]))])
    else:  # sin detalle por zona: una fila con los totales
        w.writerow([_celda(v) for v in (
            c["emergencia"], "Total", c["gravedad"], c["personasAfectadas"], c["heridos"],
            c["desaparecidos"], c["fallecidos"], c["viviendasAfectadas"],
            c["recursosDisponibles"], c["recursosRequeridos"], "")])
    return salida.getvalue().encode("utf-8-sig")
