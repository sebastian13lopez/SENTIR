"""Portal de documentación: reúne en /docs los contratos OpenAPI de todos los servicios."""
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

SERVICIOS = {
    "identidad": "Identidad",
    "emergencias": "Emergencias",
    "analisis": "Análisis de la Autoridad",
    "ubicacion": "Ubicación y Zonas",
    "reportes": "Reportes",
}

app = FastAPI(title="SENTIR - Portal", docs_url=None, openapi_url=None, redoc_url=None)

CDN = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14"


@app.get("/")
def inicio():
    return {"proyecto": "SENTIR - Módulo Autoridad Analítica", "documentacion": "/docs",
            "servicios": {k: {"docs": f"/docs/{k}", "salud": f"/salud/{k}"} for k in SERVICIOS}}


@app.get("/docs", response_class=HTMLResponse)
def documentacion():
    urls = ",".join(f'{{url:"/openapi/{k}.json",name:"{v}"}}' for k, v in SERVICIOS.items())
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>SENTIR - API</title>
<link rel="stylesheet" href="{CDN}/swagger-ui.css"></head>
<body><div id="ui"></div>
<script src="{CDN}/swagger-ui-bundle.js"></script>
<script src="{CDN}/swagger-ui-standalone-preset.js"></script>
<script>
SwaggerUIBundle({{dom_id:"#ui", urls:[{urls}], persistAuthorization:true,
  presets:[SwaggerUIBundle.presets.apis, SwaggerUIStandalonePreset],
  layout:"StandaloneLayout"}});
</script></body></html>"""
