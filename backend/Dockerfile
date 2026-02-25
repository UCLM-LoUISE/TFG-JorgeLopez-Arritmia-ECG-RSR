# ── Imagen base: Python 3.11 sobre Debian slim (mínima) ─────────────
FROM python:3.11-slim

# No generar .pyc ni bufferear stdout/stderr (mejor para logs Docker)
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Directorio de trabajo dentro del contenedor
WORKDIR /app

# Instalar dependencias primero (capa cacheada si requirements.txt no cambia)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copiar el código fuente de la aplicación
COPY . .

# Crear directorio para datos persistentes (montado como volumen en producción)
RUN mkdir -p /data

# Puerto que expone uvicorn
EXPOSE 8000

# Arrancar uvicorn con --reload para hot-reload en desarrollo
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]