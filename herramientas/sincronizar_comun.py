"""Copia comun/base.py dentro de cada servicio (cada uno se despliega por separado)."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SERVICIOS = ("identidad", "ubicacion", "emergencias", "analisis", "reportes")

if __name__ == "__main__":
    contenido = (RAIZ / "comun" / "base.py").read_text(encoding="utf-8")
    for nombre in SERVICIOS:
        (RAIZ / "servicios" / nombre / "base.py").write_text(contenido, encoding="utf-8", newline="\n")
        print("actualizado servicios/" + nombre + "/base.py")
