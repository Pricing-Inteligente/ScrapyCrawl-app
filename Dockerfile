# Imagen base
FROM python:3.9-slim

# Evitar buffering en stdout/stderr
ENV PYTHONUNBUFFERED=1

# Crear directorio de la app
WORKDIR /app

# Copiar requirements primero para aprovechar cache de Docker
COPY requirements.txt .

# Instalar dependencias
RUN pip install --no-cache-dir -r requirements.txt

# Copiar el resto del proyecto
COPY . .

# Comando por defecto (puede sobrescribirse desde Airflow)
# CMD ["scrapy", "crawl", "simple_product_spider"]

