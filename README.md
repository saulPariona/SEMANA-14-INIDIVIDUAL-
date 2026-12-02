
# product_service — Django REST + Docker

Práctica individual Semana 14 (Desarrollo de Aplicaciones Web).
Servicio REST de productos con **Django 5 + Django REST Framework**, contenerizado con
**Docker (multi-stage, usuario no-root)** y orquestado con **Docker Compose** junto a
**PostgreSQL 15** en un contenedor separado.

## Arquitectura

```mermaid
flowchart LR
    Cliente["Cliente<br/>(Postman / navegador)"]

    subgraph Host["Host (Docker Desktop)"]
        subgraph Front["red: frontend"]
            P1(("8080"))
            P2(("8081"))
        end

        subgraph Back["red: backend (internal: true)"]
            Web1["web #1<br/>gunicorn + Django"]
            Web2["web #2<br/>(al escalar)"]
            Migrate["migrate<br/>(tarea única)"]
            DB[("db<br/>PostgreSQL 15")]
        end

        Vol[["volumen pgdata"]]
    end

    Cliente --> P1 --> Web1
    Cliente --> P2 --> Web2
    Web1 -->|5432| DB
    Web2 -->|5432| DB
    Migrate -->|migrate| DB
    DB --- Vol
```

| Servicio | Imagen | Puerto al host | Redes | Función |
|---|---|---|---|---|
| `db` | `postgres:15` | **ninguno** | backend | Base de datos, datos persistidos en el volumen `pgdata` |
| `migrate` | `product_service:latest` | — | backend | Ejecuta `manage.py migrate` una vez y termina |
| `web` | `product_service:latest` | `8080-8081` | backend + frontend | API con gunicorn; escalable a 2 réplicas |

## Estructura

```
product_service/
├── .env.example          # Plantilla de variables (el .env real no se sube)
├── .dockerignore         # Archivos excluidos del build
├── .gitignore
├── docker-compose.yml    # Servicios db + migrate + web, volumen y redes
├── Dockerfile            # Multi-stage (builder + runtime), usuario no-root, HEALTHCHECK
├── requirements.txt
├── requests.http         # Pruebas rápidas con la extensión REST Client
├── manage.py
├── product_service/
│   ├── settings.py       # Lee todo de variables de entorno; PostgreSQL si DB_HOST existe
│   ├── urls.py
│   └── wsgi.py
└── api/
    ├── models.py         # Modelo Product
    ├── serializers.py    # ProductSerializer
    ├── views.py          # ProductViewSet
    ├── urls.py
    ├── health.py         # Endpoint /health/
    └── migrations/       # 0001 modelo, 0002 datos de ejemplo
```

## Modelo `Product`

| Campo | Tipo | Notas |
|---|---|---|
| `nombre` | CharField(120) | |
| `precio` | Decimal(10,2) | Debe ser > 0 |
| `stock` | PositiveInteger | |
| `categoria` | CharField(60) | |
| `creado` / `actualizado` | DateTime | Automáticos, solo lectura |

Se cargan 5 productos de ejemplo automáticamente con la migración `0002_seed_products`.

## Endpoints

| Método | Ruta | Descripción | Respuesta |
|---|---|---|---|
| GET | `/health/` | Estado del servicio y de la DB | `200` si la DB responde, `503` si no |
| GET | `/api/products/` | Listar productos (paginado, 20 por página) | `200` |
| POST | `/api/products/` | Crear producto | `201` / `400` |
| GET | `/api/products/{id}/` | Detalle | `200` / `404` |
| PUT / PATCH | `/api/products/{id}/` | Actualizar | `200` / `400` |
| DELETE | `/api/products/{id}/` | Eliminar | `204` |

Ejemplo de `/health/`:

```json
{"status": "healthy", "database": "connected", "engine": "postgresql", "host": "214e308de817"}
```

`host` es el ID del contenedor que respondió: sirve para comprobar el escalado.

Cuerpo de ejemplo para `POST /api/products/`:

```json
{"nombre": "Audifonos", "precio": "99.90", "stock": 15, "categoria": "Audio"}
```

## Instalación y despliegue

### Requisitos
- Docker Desktop con Docker Compose v2
- (Opcional, para desarrollo sin Docker) Python 3.11+

### Con Docker (recomendado)

```bash
git clone https://github.com/saulPariona/SEMANA-14-INIDIVIDUAL-.git
cd SEMANA-14-INIDIVIDUAL-

cp .env.example .env          # y cambiar DJANGO_SECRET_KEY y POSTGRES_PASSWORD

docker compose up --build -d  # construye la imagen y levanta db -> migrate -> web
docker compose ps             # db y web deben verse "healthy", migrate "Exited (0)"

curl http://localhost:8080/health/
curl http://localhost:8080/api/products/
```

Comandos de operación:

```bash
docker compose logs web             # logs de la aplicación (gunicorn + Django)
docker compose logs -f              # todos los logs en vivo
docker compose up -d --scale web=2  # escalar a 2 réplicas (puertos 8080 y 8081)
docker stats                        # uso de CPU / memoria por contenedor
docker compose down                 # detener (conserva los datos)
docker compose down -v              # detener y borrar el volumen de la DB
```

### Sin Docker (desarrollo con runserver)

Si `DB_HOST` no está definido, `settings.py` usa SQLite (solo para desarrollo local, nunca en producción):

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (Linux/Mac: source venv/bin/activate)
pip install -r requirements.txt
set DJANGO_DEBUG=True          # Linux/Mac: export DJANGO_DEBUG=True
python manage.py migrate
python manage.py runserver
```

> Si ya existe un `.env` con `DB_HOST=db`, renómbralo temporalmente: ese host solo existe dentro de la red de Docker.

## Decisiones técnicas

**Dockerfile**
- **Multi-stage**: la etapa `builder` instala `build-essential` y las dependencias en un virtualenv (`/opt/venv`); la etapa `runtime` copia solo ese virtualenv y el código. El compilador no llega a la imagen final.
- **Caché de capas**: se copia `requirements.txt` antes que el código, así un cambio en el código no reinstala dependencias.
- **`pip install --no-cache-dir`** para no guardar la caché de pip dentro de la imagen.
- **Usuario no-root** (`app`): verificado con `docker exec product_service-web-1 whoami` → `app`.
- **`.dockerignore`** excluye `venv/`, `__pycache__/`, `.git/`, `.env`, `db.sqlite3`.
- **`HEALTHCHECK`** llama a `/health/` con Python (la imagen slim no trae `curl`).
- **gunicorn en forma exec** (`CMD ["gunicorn", ...]`): gunicorn es PID 1, recibe `SIGTERM` y termina las peticiones en curso (`--graceful-timeout 20`, `stop_grace_period: 25s` en Compose). Nunca `runserver`.

**Docker Compose**
- **Sin credenciales en el YAML**: todo viene de `.env` (`env_file` en web e interpolación `${...}` en db). Se sube solo `.env.example`.
- **La DB no expone puerto al host** y vive en la red `backend` marcada `internal: true` (sin salida a internet). Solo `web` está además en `frontend` para publicar su puerto.
- **Volumen `pgdata`**: los datos sobreviven a `docker compose down`.
- **Servicio `migrate` separado**: las migraciones corren una sola vez antes de `web` (`service_completed_successfully`). Si cada réplica de `web` migrara al arrancar, al escalar a 2 competirían por aplicar las mismas migraciones.
- **Rango de puertos `8080-8081`**: un puerto fijo impide `--scale web=2` (dos contenedores no pueden publicar el mismo puerto del host). Con el rango, cada réplica toma uno libre.
- **`depends_on` con `condition: service_healthy`**: `web` no arranca hasta que `pg_isready` responde.

**Health check**
- Ejecuta `SELECT 1` contra la DB. Devuelve `200` solo si responde; si falla, `503` y registra el error en el log.
- Probado: con `docker compose stop db` responde `503 {"status": "unhealthy", "database": "unavailable"}`; al volver a levantar la DB vuelve a `200` sin reiniciar `web`.

**Django**
- `DJANGO_SECRET_KEY` es obligatoria fuera de DEBUG (no hay clave fija en el código).
- `connect_timeout=3` en la conexión a PostgreSQL para que `/health/` falle rápido si la DB no está.
- Logs a stdout para verlos con `docker compose logs`.

## Validación realizada

| Prueba | Resultado |
|---|---|
| `runserver` local (SQLite) | `/health/` 200, `/api/products/` lista 5 productos |
| `docker compose up --build` | db `healthy`, migrate `Exited (0)`, web `healthy` |
| `GET /api/products/` | 200, 5 productos |
| `POST /api/products/` válido | 201 |
| `POST` con precio negativo | 400 `{"precio": ["El precio debe ser mayor a 0."]}` |
| `--scale web=2` | 2 réplicas `healthy` en 8080 y 8081, cada una con distinto `host` |
| `docker stats` | db ≈ 39 MiB, cada web ≈ 97 MiB, CPU < 1 % en reposo |
| DB detenida | `/health/` → 503; al reiniciar la DB → 200 |
| Usuario del contenedor | `app` (no root) |

## Problemas encontrados

1. **Conflicto de puertos**: otro proyecto local ya usaba el `8001`. Se movió el rango a `8080-8081` (configurable con `WEB_PORTS` en `.env`).
2. **Migraciones al escalar**: correr `migrate` dentro del arranque de `web` haría que 2 réplicas migraran a la vez. Se resolvió con el servicio `migrate` de un solo uso.
3. **Imagen slim sin `curl`**: el `HEALTHCHECK` usa `urllib` de Python en lugar de `curl`, para no instalar paquetes extra.
4. **`makemigrations` en Windows**: Django intentó formatear la migración con `black` y el control de aplicaciones de Windows lo bloqueó; la migración sí se generó correctamente.

## Evidencias

Las capturas van en [`docs/screenshots/`](docs/screenshots/):
`docker compose ps`, respuesta de `/health/`, `docker stats`, Postman con `GET /api/products/` y `docker compose logs web`.
