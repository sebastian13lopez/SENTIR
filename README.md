# SENTIR – Módulo Autoridad Analítica (SOA)

Backend orientado a servicios para la app móvil SENTIR Autoridad.
FastAPI · Pydantic · PostgreSQL (Supabase) · Vercel Services.

**Grupo 6:** Sebastián López Rincón (0192061) · Wilmer Casadiegos Flores (0192067) ·
Marcos Castellanos Sánchez (0192059) · Ismael Duván Miranda (0192037)
**Docente:** Ing. Didier Fernando Guerrero Sumalave

**Producción:** https://sentir-tawny.vercel.app · Documentación: https://sentir-tawny.vercel.app/docs

## Servicios

| Servicio | Rutas públicas | Esquema propio | Consume |
|---|---|---|---|
| identidad | `POST /auth/login` | `identidad` | – |
| ubicacion | `GET /gravedad/criterios` (más rutas `/interno`) | `ubicacion` | – |
| emergencias | `GET/POST /emergencias`, `GET/PUT/PATCH/DELETE /emergencias/{id}`, `GET /emergencias/{id}/ubicacion` | `emergencias` | ubicacion |
| analisis | `GET /inicio`, `GET /emergencias/{id}/resumen`, `GET /zonas`, `GET /zonas/{id}` | – | emergencias, ubicacion, reportes |
| reportes | `POST/GET /reportes`, `GET /reportes/{id}/archivo` | `reportes` | emergencias, ubicacion |
| portal | `GET /`, `GET /docs` | – | – |

Todas las rutas piden `Authorization: Bearer <token>`, excepto el login, `/gravedad/criterios`,
`/salud/*` y la documentación.

## Estructura

```
comun/base.py        código compartido (fuente única)
servicios/<nombre>/  un servicio FastAPI desplegable, con sus requisitos
sql/supabase.sql     tablas y datos de prueba de Ocaña
vercel.json          servicios, bindings y rutas
herramientas/        ejecución local y sincronización del código compartido
pruebas/             pruebas de extremo a extremo
docs/                ejemplos reales de solicitud y respuesta
```

Si edita `comun/base.py`, ejecute `python herramientas/sincronizar_comun.py`.

## 1. Base de datos en Supabase

1. Cree un proyecto en Supabase.
2. En **SQL Editor**, pegue y ejecute `sql/supabase.sql`.
3. En **Connect**, copie la cadena **Transaction pooler** (puerto 6543).

## 2. Ejecutar en local

Requiere Python 3.12 o superior.

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
```
```powershell
Copy-Item .env.example .env
```

Complete `DATABASE_URL` y `JWT_SECRET` en `.env` y luego:

```powershell
.venv\Scripts\python herramientas\ejecutar_local.py
```

Documentación: http://localhost:8000/docs.
La app en el emulador ya apunta a `http://10.0.2.2:8000/`.

## 3. Probar

Con los servicios en marcha, en otra terminal:

```powershell
.venv\Scripts\python pruebas\probar_api.py
```

Usuario de prueba: `gestion.riesgo@ocana.gov.co` / `sentir2026`.
Es una credencial pública de demostración: cámbiela si va a guardar datos reales.

## 4. Desplegar en Vercel

1. Suba **el contenido de esta carpeta** como raíz del repositorio.
2. En Vercel, **Add New → Project** e importe el repositorio.
3. En **Environment Variables** agregue `DATABASE_URL` y `JWT_SECRET`
   (texto aleatorio de 32 caracteres o más).
4. **Deploy**. Las variables `UBICACION_URL`, `EMERGENCIAS_URL` y `REPORTES_URL` las crean
   los *bindings* de `vercel.json`; no las agregue a mano.
5. Verifique:

```powershell
.venv\Scripts\python pruebas\probar_api.py https://SU-PROYECTO.vercel.app
```

> Vercel Services está en **beta**. Si el panel pide un *Framework Preset*, elija **Services**.
> Si Vercel pide iniciar sesión para abrir la URL, revise **Settings → Deployment Protection**:
> la app móvil necesita la URL de producción sin protección.

## 5. Entregar a Tópicos

- URL base (con `/` final) para `URL_BASE` en `datos/SentirApi.kt`.
- Encabezado: `Authorization: Bearer <token>` (la app ya lo envía).
- Documentación: `<URL>/docs`. Ejemplos: `docs/ejemplos_api.md`.

## Códigos de estado

| Código | Cuándo |
|---|---|
| 200 / 201 / 204 | Consulta o cambio correcto / creado / eliminado |
| 401 | Sin token, token vencido o credenciales incorrectas |
| 403 | El token no tiene el rol de autoridad |
| 404 | El recurso no existe |
| 422 | Datos no válidos |
| 503 | La base de datos o un servicio interno no responde |

## Créditos

El contrato JSON, los datos de ejemplo y el criterio de gravedad provienen de la app y la API de
pruebas del equipo de Tópicos (Luisa Fernanda Ovallos Carrascal y Geily Nathalia Duran Torrado).
