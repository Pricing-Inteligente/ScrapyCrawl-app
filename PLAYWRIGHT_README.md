# Playwright Integration - Scrapy Dynamic Content

## 🎯 Descripción

Este proyecto ahora utiliza `scrapy-playwright` para renderizar contenido dinámico de páginas web antes de extraer el HTML. Esto resuelve el problema de los placeholders y valores dinámicos que no se cargan con scraping tradicional.

## ✅ ¿Qué se implementó?

### 1. **Estrategias Genéricas de Carga**
El spider ahora espera automáticamente a que el contenido dinámico se cargue usando:

- ✅ **Network Idle**: Espera hasta que no haya actividad de red
- ✅ **Scroll Progresivo**: Hace scroll en 4 etapas para activar lazy loading
- ✅ **Esperas Inteligentes**: Pausas estratégicas para permitir que JS se ejecute
- ✅ **Sin Selectores Específicos**: Funciona para cualquier retail sin configuración adicional

### 2. **Configuración Plug & Play**
No necesitas:
- ❌ Conocer la estructura de cada retail
- ❌ Agregar selectores CSS/XPath específicos
- ❌ Modificar código para nuevas páginas
- ❌ Preocuparte por el tipo de framework (React, Vue, Angular, etc.)

## 🚀 Cómo Usar

### Opción 1: Sin Docker (Desarrollo Local)

1. **Instalar dependencias**:
```bash
pip install -r requirements.txt
```

2. **Instalar navegadores de Playwright**:
```bash
playwright install chromium
playwright install-deps
```

3. **Ejecutar el spider**:
```bash
scrapy crawl simple_product_spider
```

### Opción 2: Con Docker (Producción)

1. **Construir la imagen**:
```bash
docker build -t scraper_app .
```

2. **Ejecutar el contenedor**:
```bash
docker run scraper_app scrapy crawl simple_product_spider
```

## 🔧 Configuración

### `settings.py`

La configuración principal está en `settings.py`:

```python
# Handlers para Playwright
DOWNLOAD_HANDLERS = {
    "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
}

# Tipo de navegador
PLAYWRIGHT_BROWSER_TYPE = 'chromium'

# Opciones de lanzamiento (headless, sin sandbox para Docker)
PLAYWRIGHT_LAUNCH_OPTIONS = {
    'headless': True,
    'args': ['--no-sandbox', '--disable-dev-shm-usage']
}

# Timeout de navegación
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 30000  # 30 segundos
```

### `simple_product_spider.py`

El spider está configurado para usar Playwright automáticamente:

```python
yield scrapy.Request(
    url=row["URL"],
    callback=self.parse,
    meta={
        'playwright': True,  # 🔑 Activa Playwright
        'playwright_page_methods': [
            # Estrategias genéricas de espera
            PageMethod('wait_for_load_state', 'networkidle'),
            PageMethod('evaluate', 'window.scrollTo(0, document.body.scrollHeight / 4)'),
            PageMethod('wait_for_timeout', 800),
            # ... más métodos
        ],
        # ... metadata del producto
    }
)
```

## 📊 Estrategia de Espera

### Flujo de Carga:

1. **Network Idle** (automático)
   - Espera hasta que no haya requests HTTP activas
   - Detecta cuando el contenido dinámico terminó de cargar

2. **Scroll Progresivo** (4 etapas)
   - 25% → espera 800ms
   - 50% → espera 800ms
   - 75% → espera 800ms
   - 100% → espera 2000ms (carga final)

3. **Regreso al inicio**
   - Scroll a top para capturar todo el DOM
   - Espera 500ms final

**⏱️ Tiempo total aproximado: ~6-10 segundos por página**

## 🐛 Debugging

### Ver logs de Playwright

Los logs del middleware están disponibles:

```bash
# Activar el middleware de logging (opcional)
# En settings.py agregar:
DOWNLOADER_MIDDLEWARES = {
    "scraper_app.middlewares.PlaywrightDynamicContentMiddleware": 585,
}
```

### Modo No-Headless (para ver el navegador)

Para debug visual, cambiar en `settings.py`:

```python
PLAYWRIGHT_LAUNCH_OPTIONS = {
    'headless': False,  # 👈 Ver el navegador
    'args': ['--no-sandbox']
}
```

## 📦 Dependencias

### Python Packages
- `scrapy-playwright>=0.0.36`
- `playwright>=1.40.0`
- `Scrapy==2.13.2`

### Sistema (Docker)
- Chromium y sus dependencias
- Librerías de sistema para rendering (libgbm, libnss, etc.)

## 🔍 Solución de Problemas

### Error: "Browser not found"
```bash
playwright install chromium
```

### Error: "Missing dependencies"
```bash
playwright install-deps
```

### Error: Timeout en páginas lentas
Aumentar el timeout en `settings.py`:
```python
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 60000  # 60 segundos
```

### Error: Docker "executable not found"
Verificar que el Dockerfile tenga:
```dockerfile
RUN playwright install chromium
RUN playwright install-deps chromium
```

## 🎉 Ventajas de Esta Implementación

✅ **Genérica**: Funciona para cualquier retail sin modificación  
✅ **Robusta**: Maneja lazy loading automáticamente  
✅ **Eficiente**: Reusa contextos de navegador  
✅ **Escalable**: Se integra con Scrapy nativamente  
✅ **Dockerizada**: Lista para producción  
✅ **Anti-detección**: Usa Playwright con args optimizados  

## 📝 Notas

- El spider de variables (`simple_variable_spider`) **NO** usa Playwright porque el contenido es estático
- Solo el spider de productos (`simple_product_spider`) tiene Playwright activado
- Puedes desactivar Playwright para requests específicos eliminando `'playwright': True` del meta

## 🔗 Referencias

- [Scrapy-Playwright Docs](https://github.com/scrapy-plugins/scrapy-playwright)
- [Playwright Python Docs](https://playwright.dev/python/)
- [Scrapy Documentation](https://docs.scrapy.org/)

