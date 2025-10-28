# Imagen base
FROM python:3.11-slim

# Evitar buffering en stdout/stderr
ENV PYTHONUNBUFFERED=1

# Instalar dependencias del sistema (BUILD TOOLS + Playwright)
RUN apt-get update && apt-get install -y \
    # ========== Python development ==========
    python3-dev \
    # ========== BUILD ESSENTIALS ==========
    build-essential \
    gcc \
    g++ \
    make \
    pkg-config \
    # ========== Librerías de desarrollo ==========
    libffi-dev \
    libssl-dev \
    libxml2-dev \
    libxslt1-dev \
    zlib1g-dev \
    libjpeg-dev \
    libpng-dev \
    libfreetype6-dev \
    # ========== Playwright dependencies ==========
    wget \
    gnupg \
    ca-certificates \
    fonts-liberation \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libgtk-3-0 \
    libnspr4 \
    libnss3 \
    libwayland-client0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    xdg-utils \
    libu2f-udev \
    libvulkan1 \
    && rm -rf /var/lib/apt/lists/*

# Crear directorio de la app
WORKDIR /app

# Copiar requirements primero para aprovechar cache de Docker
COPY requirements.txt .

# Instalar dependencias de Python
RUN pip install --no-cache-dir -r requirements.txt

# Instalar navegadores de Playwright (Chromium)
RUN playwright install chromium
RUN playwright install-deps chromium

# Copiar el resto del proyecto
COPY . .

# Comando por defecto (puede sobrescribirse desde Airflow)
# CMD ["scrapy", "crawl", "simple_product_spider"]