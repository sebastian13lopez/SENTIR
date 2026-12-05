"""Levanta los seis servicios y una pasarela en http://localhost:8000.

La pasarela lee vercel.json, así las rutas y los bindings son los mismos que en Vercel.
Requiere las variables DATABASE_URL y JWT_SECRET (pueden ir en un archivo .env).
Uso:  python herramientas/ejecutar_local.py
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI, Request, Response

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = json.loads((RAIZ / "vercel.json").read_text(encoding="utf-8"))
PUERTO = int(os.getenv("PUERTO", "8000"))
PUERTOS = {nombre: PUERTO + i for i, nombre in enumerate(CONFIG["services"], start=1)}


def cargar_env():
    archivo = RAIZ / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8-sig").splitlines():
            if "=" in linea and not linea.lstrip().startswith("#"):
                clave, valor = linea.split("=", 1)
                os.environ.setdefault(clave.strip(), valor.strip())


def patron(origen: str) -> re.Pattern:
    return re.compile("^" + re.sub(r":\w+", r"[^/]+", origen) + "$")


RUTAS = [(patron(r["source"]), r["destination"]["service"]) for r in CONFIG["rewrites"]]
pasarela = FastAPI(docs_url=None, openapi_url=None, redoc_url=None)
cliente = httpx.AsyncClient(timeout=30)


@pasarela.api_route("/{ruta:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def reenviar(ruta: str, request: Request):
    camino = request.url.path
    servicio = next((s for p, s in RUTAS if p.match(camino)), None)
    if not servicio:
        return Response('{"detail":"Not Found"}', 404, media_type="application/json")
    destino = f"http://127.0.0.1:{PUERTOS[servicio]}{camino}"
    cabeceras = {k: v for k, v in request.headers.items() if k not in ("host", "content-length")}
    try:
        r = await cliente.request(request.method, destino, params=request.query_params.multi_items(),
                                  headers=cabeceras, content=await request.body())
    except httpx.HTTPError:
        return Response('{"detail":"Servicio no disponible"}', 503, media_type="application/json")
    salida = {k: v for k, v in r.headers.items()
              if k not in ("content-length", "transfer-encoding", "content-encoding",
                           "connection", "date", "server")}
    return Response(r.content, r.status_code, salida)


def main():
    cargar_env()
    faltan = [v for v in ("DATABASE_URL", "JWT_SECRET") if not os.getenv(v)]
    if faltan:
        sys.exit("Faltan variables de entorno: " + ", ".join(faltan))
    procesos = []
    try:
        for nombre, cfg in CONFIG["services"].items():
            entorno = dict(os.environ)
            for b in cfg.get("bindings", []):
                entorno[b["env"]] = f"http://127.0.0.1:{PUERTOS[b['service']]}"
            procesos.append(subprocess.Popen(
                [sys.executable, "-m", "uvicorn", cfg["entrypoint"], "--port", str(PUERTOS[nombre]),
                 "--log-level", "warning"], cwd=RAIZ / cfg["root"], env=entorno))
            print(f"{nombre:12} http://127.0.0.1:{PUERTOS[nombre]}")
        print(f"\nPasarela:      http://localhost:{PUERTO}   (documentación en /docs)\n")
        uvicorn.run(pasarela, host="0.0.0.0", port=PUERTO, log_level="info")
    finally:
        for p in procesos:
            p.terminate()


if __name__ == "__main__":
    main()
