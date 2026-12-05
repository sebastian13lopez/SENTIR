# Ejemplos reales de solicitud y respuesta

Capturados contra la ejecución local (PostgreSQL 17) con los datos de `sql/supabase.sql`.
El token aparece recortado.

## POST /auth/login → 200

Solicitud:
```json
{
  "correo": "gestion.riesgo@ocana.gov.co",
  "clave": "********"
}
```
Respuesta:
```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "nombre": "Coordinación CMGRD",
  "entidad": "Alcaldía de Ocaña"
}
```

## GET /emergencias → 401

```json
{
  "detail": "Debes iniciar sesión"
}
```

## GET /inicio → 200

```json
{
  "nombre": "Coordinación CMGRD",
  "entidad": "Alcaldía de Ocaña",
  "emergenciasActivas": 4,
  "reportesGenerados": 2
}
```

## GET /emergencias → 200

```json
[
  {
    "id": 1,
    "nombre": "Huracán Melissa",
    "tipo": "huracan",
    "descripcion": "Vientos fuertes y lluvias que afectan varios barrios del casco urbano",
    "municipio": "Ocaña",
    "fechaInicio": "20 sep. 2026",
    "gravedad": "alta",
    "motivo": "Alta porque: 482 personas afectadas (más de 100)",
    "zonasAfectadas": 5,
    "personasAfectadas": 841
  },
  {
    "id": 2,
    "nombre": "Inundación Río Tejo",
    "tipo": "inundacion",
    "descripcion": "Desbordamiento del río Tejo por lluvias continuas",
    "municipio": "Ocaña",
    "fechaInicio": "18 sep. 2026",
    "gravedad": "media",
    "motivo": "Media porque: 64 personas afectadas (entre 21 y 100)",
    "zonasAfectadas": 2,
    "personasAfectadas": 94
  }
]
```

## POST /emergencias → 201

Solicitud:
```json
{
  "nombre": "Vendaval barrio Santa Clara",
  "tipo": "otro",
  "descripcion": "Techos levantados por el viento",
  "municipio": "Ocaña",
  "direccion": "Barrio Santa Clara",
  "latitud": 8.242,
  "longitud": -73.359,
  "personasAfectadas": 35,
  "heridos": 2,
  "desaparecidos": 0,
  "fallecidos": 0
}
```
Respuesta:
```json
{
  "id": 7,
  "nombre": "Vendaval barrio Santa Clara",
  "tipo": "otro",
  "descripcion": "Techos levantados por el viento",
  "municipio": "Ocaña",
  "fechaInicio": "5 dic. 2026",
  "gravedad": "media",
  "motivo": "Media porque: 35 personas afectadas (entre 21 y 100)",
  "zonasAfectadas": 1,
  "personasAfectadas": 35
}
```

## GET /emergencias/7/ubicacion → 200

```json
{
  "idEmergencia": 7,
  "nombre": "Vendaval barrio Santa Clara",
  "tipo": "otro",
  "gravedad": "media",
  "fechaInicio": "5 dic. 2026",
  "ubicacion": {
    "latitud": 8.242,
    "longitud": -73.359,
    "direccion": "Barrio Santa Clara",
    "municipio": "Ocaña"
  },
  "zonas": [
    {
      "id": 12,
      "emergenciaId": 7,
      "emergencia": "Vendaval barrio Santa Clara",
      "nombre": "Barrio Santa Clara",
      "latitud": 8.242,
      "longitud": -73.359,
      "gravedad": "media",
      "motivo": "Media porque: 35 personas afectadas (entre 21 y 100)",
      "personasAfectadas": 35
    }
  ]
}
```

## GET /emergencias/7/resumen → 200

```json
{
  "id": 7,
  "nombre": "Vendaval barrio Santa Clara",
  "tipo": "otro",
  "fechaInicio": "5 dic. 2026",
  "gravedad": "media",
  "motivos": [
    "La zona más grave es Barrio Santa Clara",
    "35 personas afectadas (entre 21 y 100)",
    "2 personas heridas"
  ],
  "zonasAfectadas": 1,
  "zonasMonitoreadas": 1,
  "personasAfectadas": 35,
  "personasRegistradas": 35,
  "recursosDisponibles": 0,
  "recursosRequeridos": 0,
  "porcentajeRecursos": 100,
  "actualizado": "16:16"
}
```

## GET /zonas?emergenciaId=7 → 200

```json
[
  {
    "id": 12,
    "emergenciaId": 7,
    "emergencia": "Vendaval barrio Santa Clara",
    "nombre": "Barrio Santa Clara",
    "latitud": 8.242,
    "longitud": -73.359,
    "gravedad": "media",
    "motivo": "Media porque: 35 personas afectadas (entre 21 y 100)",
    "personasAfectadas": 35
  }
]
```

## GET /zonas/12 → 200

```json
{
  "id": 12,
  "emergenciaId": 7,
  "emergencia": "Vendaval barrio Santa Clara",
  "nombre": "Barrio Santa Clara",
  "latitud": 8.242,
  "longitud": -73.359,
  "gravedad": "media",
  "motivos": [
    "35 personas afectadas (entre 21 y 100)",
    "2 personas heridas"
  ],
  "personasAfectadas": 35,
  "heridos": 2,
  "desaparecidos": 0,
  "fallecidos": 0,
  "viviendasAfectadas": 0,
  "recursosDisponibles": 0,
  "recursosRequeridos": 0,
  "necesidades": [],
  "actualizado": "Hace un momento"
}
```

## GET /gravedad/criterios → 200

```json
{
  "criterios": [
    {
      "nombre": "Personas afectadas",
      "alta": "Más de 100",
      "media": "De 21 a 100",
      "baja": "20 o menos"
    },
    {
      "nombre": "Heridos, desaparecidos o fallecidos",
      "alta": "Hay desaparecidos o fallecidos",
      "media": "Solo hay heridos",
      "baja": "Ninguno"
    },
    {
      "nombre": "Recursos cubiertos",
      "alta": "Menos del 50 %",
      "media": "Del 50 % al 80 %",
      "baja": "Más del 80 %"
    }
  ],
  "regla": "La zona toma el nivel más alto que cumpla en cualquiera de los criterios."
}
```

## POST /reportes → 201

Solicitud:
```json
{
  "emergenciaId": 1,
  "tipo": "Reporte de situación actual",
  "formato": "PDF",
  "incluirZonas": true
}
```
Respuesta:
```json
{
  "id": 3,
  "emergenciaId": 1,
  "nombre": "Reporte - Huracán Melissa",
  "tipo": "Reporte de situación actual",
  "formato": "PDF",
  "fecha": "5 dic. 2026, 16:16"
}
```

## GET /reportes → 200

```json
[
  {
    "id": 3,
    "emergenciaId": 1,
    "nombre": "Reporte - Huracán Melissa",
    "tipo": "Reporte de situación actual",
    "formato": "PDF",
    "fecha": "5 dic. 2026, 16:16"
  }
]
```

## PATCH /emergencias/7 → 200

Solicitud:
```json
{
  "activa": false
}
```
Respuesta:
```json
{
  "id": 7,
  "nombre": "Vendaval barrio Santa Clara",
  "tipo": "otro",
  "descripcion": "Techos levantados por el viento",
  "municipio": "Ocaña",
  "fechaInicio": "5 dic. 2026",
  "gravedad": "media",
  "motivo": "Media porque: 35 personas afectadas (entre 21 y 100)",
  "zonasAfectadas": 1,
  "personasAfectadas": 35,
  "activa": false
}
```

## DELETE /emergencias/7 → 204

(sin cuerpo)

## GET /emergencias/7 → 404

```json
{
  "detail": "La emergencia no existe"
}
```

## POST /emergencias → 422

Solicitud:
```json
{
  "nombre": "x",
  "tipo": "terremoto",
  "latitud": 8,
  "longitud": -73
}
```
Respuesta:
```json
{
  "detail": [
    {
      "type": "literal_error",
      "loc": [
        "body",
        "tipo"
      ],
      "msg": "Input should be 'inundacion', 'deslizamiento', 'incendio', 'huracan', 'sismo' or 'otro'",
      "input": "terremoto",
      "ctx": {
        "expected": "'inundacion', 'deslizamiento', 'incendio', 'huracan', 'sismo' or 'otro'"
      }
    }
  ]
}
```
