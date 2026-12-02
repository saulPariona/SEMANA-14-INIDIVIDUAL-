# syntax=docker/dockerfile:1

# ---------- Etapa 1: builder ----------
# Instala dependencias en un virtualenv aislado. Las herramientas de
# compilacion quedan en esta etapa y NO pasan a la imagen final.
FROM python:3.11-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Solo requirements.txt primero: si el codigo cambia pero las dependencias
# no, Docker reutiliza esta capa cacheada.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt


# ---------- Etapa 2: runtime ----------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Usuario sin privilegios (nunca correr como root)
RUN groupadd --system app && useradd --system --gid app --home-dir /app --no-create-home app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app . .

USER app

EXPOSE 8000

# Docker marca el contenedor "unhealthy" si /health/ no devuelve 200
# (es decir, si la DB no responde). Se usa Python porque la imagen slim no trae curl.
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/', timeout=4).status == 200 else 1)" || exit 1

# Gunicorn (servidor WSGI de produccion), nunca runserver.
# Forma exec -> gunicorn es PID 1 y recibe SIGTERM para un apagado ordenado.
CMD ["gunicorn", "product_service.wsgi:application", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "2", \
     "--timeout", "30", \
     "--graceful-timeout", "20", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
