# CLAUDE.md — Contexto del proyecto piso-facturas

## Qué es este proyecto

Aplicación web minimalista desplegada en una Raspberry Pi para controlar los gastos mensuales del piso. Permite ver el estado de cada factura por mes, marcarlas como pagadas subiendo el PDF, y consultar el histórico por año.

## Stack técnico

| Capa | Tecnología |
|------|-----------|
| Backend | Python 3.13 + FastAPI |
| Templates | Jinja2 (server-side rendering, sin JS) |
| Base de datos | SQLite en `/data/facturas.db` |
| Almacenamiento PDFs | `/data/uploads/` |
| Estilos | CSS puro (tema oscuro) |
| Despliegue | Docker + Docker Compose en Raspberry Pi |

## Estructura de ficheros

```
piso-facturas/
├── app/
│   ├── main.py                  # FastAPI: rutas, lógica, BD
│   ├── static/
│   │   └── styles.css           # CSS completo, tema oscuro
│   └── templates/
│       └── index.html           # Template Jinja2 único
├── data/                        # Volumen Docker (NO en git)
│   ├── facturas.db              # SQLite
│   └── uploads/                 # PDFs subidos
├── docker-compose.yml
├── Dockerfile
├── .dockerignore
├── .gitignore
├── requirements.txt
├── README.md
└── CLAUDE.md                    # Este fichero
```

## Base de datos (SQLite)

### Tabla `bills`
| Campo | Tipo | Descripción |
|-------|------|-------------|
| id | INTEGER PK | Autoincremental |
| month | TEXT | Formato `YYYY-MM` (ej: `2026-03`) |
| service | TEXT | `alquiler`, `luz`, `agua`, `gas` |
| expected_amount | REAL | Importe esperado |
| paid | INTEGER | 0 = pendiente, 1 = pagado |
| pdf_filename | TEXT | Nombre del PDF subido |
| uploaded_at | TEXT | ISO timestamp de la subida |

Restricción UNIQUE en `(month, service)`.

### Tabla `settings`
Almacena los importes base editables. Claves: `amount_alquiler`, `amount_luz`, `amount_agua`, `amount_gas`.

## Servicios y lógica especial

- **Alquiler**: 850€ — aplica todos los meses
- **Luz**: 60€ — aplica todos los meses
- **Agua**: 35€ — aplica todos los meses
- **Gas**: 45€ — **solo aplica en meses pares** (febrero, abril, junio…)

Lógica en `is_applicable()` en `main.py`.

## Rutas API

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/` | Dashboard principal, param `?year=YYYY` |
| POST | `/upload` | Subir PDF y marcar factura como pagada |
| GET | `/pdf/{filename}` | Servir un PDF almacenado |
| GET | `/static/*` | Archivos estáticos (CSS) |

## Despliegue en Raspberry Pi

- **IP local**: `192.168.0.87`
- **Puerto**: `8090` (mapeado al `8000` interno del contenedor)
- **URL**: `http://192.168.0.87:8090`
- **Directorio**: `/home/raspberry/docker/piso-facturas/`

### Comandos útiles

```bash
# Rebuildar y levantar (necesario tras cambios en app/)
docker compose -f ~/docker/piso-facturas/docker-compose.yml up -d --build

# Solo reiniciar (sin cambios de código)
docker compose -f ~/docker/piso-facturas/docker-compose.yml restart

# Ver logs
docker logs piso-facturas -f
```

> **Importante**: `data/` está montado como volumen Docker, no se copia en la imagen. Los cambios en `app/` requieren `--build` para ser efectivos.

## CSS y caché

El CSS incluye cache-busting automático: el template recibe `version` (timestamp del fichero CSS) y lo añade como query param `?v={{ version }}`. Esto evita que el navegador sirva CSS cacheado tras un rebuild.

## Diseño UI

- Tema oscuro con variables CSS en `:root`
- Grid responsive: 4 col (>1300px) → 3 col → 2 col → 1 col (mobile)
- Cards de mes colapsables con `<details>/<summary>` HTML nativo (sin JS)
  - Por defecto todas las cards salen colapsadas al cargar la página
  - Icono `▶` que rota 90° al expandir
  - `align-items: start` en el grid para que las cards no se estiren al abrir vecinas
- Estados de factura: `pagado` (verde), `pendiente` (naranja), `no_aplica` (gris)

## Historial de cambios relevantes

- **v1**: App inicial con FastAPI + SQLite, grid 4 columnas, tema oscuro
- **v2**: Cards de mes colapsables con `<details>/<summary>`, cache-busting en CSS
