import os

# -------------------------------- Environment Variables ------------------------------- #
IS_PROD = True if os.environ.get("IS_PROD", "False") == "True" else False
MONGO_RESTART = True if os.environ.get("MONGO_RESTART", "False") == "True" else False

# ---------------- MongoDB ----------------
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://host.docker.internal:27017")

# NOTA: Con la nueva estructura retail-based, MONGO_PRODUCTS_DB ya no se usa directamente
# Las BDs de productos se crean dinámicamente: raw_productos_playwright_{retail} o TEST_raw_productos_playwright_{retail}
#MONGO_PRODUCTS_DB  = "raw_productos_playwright" if IS_PROD else "TEST_raw_productos_playwright"
MONGO_VARIABLES_DB = "raw_variables_playwright" if IS_PROD else "TEST_raw_variables_playwright"

MONGO_COLLECTION = "" # La colección se define dinámicamente en el pipeline

# ---------------- Pipelines ----------------
ITEM_PIPELINES = {
    'scraper_app.pipelines.CleanRawHtmlPipeline': 100,
    # Raw HTML divided
    "scraper_app.pipelines.ProductMongoPipeline": 200,
    "scraper_app.pipelines.VariableMongoPipeline": 210,
}

# ---------------- Paths ----------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) # Define el directorio base del proyecto

# ---------------- Boot-time Logging ----------------
print("[SETTINGS] =========================================")
print(f"[SETTINGS] IS_PROD={IS_PROD}")
print(f"[SETTINGS] MONGO_RESTART={MONGO_RESTART}")
print(f"[SETTINGS] MONGO_URI={MONGO_URI}")
print(f"[SETTINGS] PRODUCTS: Retail-based DBs (raw_productos_playwright_{{retail}})")
print(f"[SETTINGS] MONGO_VARIABLES_DB={MONGO_VARIABLES_DB}")
print("[SETTINGS] =========================================")

# ---------------- Logging ----------------

# Sobreescribir el archivo al inicio de cada run
if os.path.exists("logs/scrapy_run.log"):
    with open("logs/scrapy_run.log", "w") as f:
        f.truncate(0)

LOG_FILE = "logs/scrapy_run.log"
LOG_LEVEL = "INFO"  # Levels: CRITICAL, ERROR, WARNING, INFO, DEBUG

# -------------------------------- Scrapy settings ------------------------------- #
# Scrapy settings for scraper_app project
#
# For simplicity, this file contains only settings considered important or
# commonly used. You can find more settings consulting the documentation:
#
#     https://docs.scrapy.org/en/latest/topics/settings.html
#     https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
#     https://docs.scrapy.org/en/latest/topics/spider-middleware.html

BOT_NAME = "scraper_app"

SPIDER_MODULES = ["scraper_app.spiders"]
NEWSPIDER_MODULE = "scraper_app.spiders"

ADDONS = {}


# Crawl responsibly by identifying yourself (and your website) on the user-agent
#USER_AGENT = "scraper_app (+http://www.yourdomain.com)"

# Obey robots.txt rules
ROBOTSTXT_OBEY = True

# Concurrency and throttling settings
CONCURRENT_REQUESTS = 16
CONCURRENT_REQUESTS_PER_DOMAIN = 4  # o 8 según lo permita el servidor
DOWNLOAD_DELAY = 0.2 
DOWNLOAD_TIMEOUT = 60  # Aumentado a 60 segundos para sitios lentos

# ============================================================
# Retry Configuration - Reintentos automáticos
# ============================================================
RETRY_ENABLED = True
RETRY_TIMES = 3  # Número de reintentos antes de rendirse
RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429, 403, 404]  # Códigos HTTP a reintentar
RETRY_PRIORITY_ADJUST = -1  # Prioridad más baja para reintentos

# HttpError middleware - permitir que los errores HTTP lleguen al errback
HTTPERROR_ALLOWED_CODES = []  # Dejar vacío para usar el comportamiento por defecto
HTTPERROR_ALLOW_ALL = False  # No permitir todos los códigos, solo reintentar los específicos  

# Disable cookies (enabled by default)
#COOKIES_ENABLED = False

# Disable Telnet Console (enabled by default)
#TELNETCONSOLE_ENABLED = False

# Override the default request headers:
#DEFAULT_REQUEST_HEADERS = {
#    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
#    "Accept-Language": "en",
#}

# Enable or disable spider middlewares
# See https://docs.scrapy.org/en/latest/topics/spider-middleware.html
#SPIDER_MIDDLEWARES = {
#    "scraper_app.middlewares.ScraperAppSpiderMiddleware": 543,
#}

# Enable or disable downloader middlewares
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html
#DOWNLOADER_MIDDLEWARES = {
#    "scraper_app.middlewares.PlaywrightDynamicContentMiddleware": 585,
#}

# ============================================================
# Playwright Configuration for Dynamic Content
# ============================================================
DOWNLOAD_HANDLERS = {
    "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
}

PLAYWRIGHT_BROWSER_TYPE = 'chromium'

PLAYWRIGHT_LAUNCH_OPTIONS = {
    'headless': True,
    'args': [
        '--no-sandbox',
        '--disable-dev-shm-usage',
        '--disable-blink-features=AutomationControlled',
        '--disable-web-security',
    ]
}

# Configuraciones adicionales de Playwright
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = 60000  # 60 segundos - aumentado para sitios lentos
PLAYWRIGHT_MAX_CONTEXTS = 10  # Número máximo de contextos de navegador
PLAYWRIGHT_CONTEXTS = {
    "default": {
        "viewport": {"width": 1920, "height": 1080},
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "ignore_https_errors": True,  # Ignorar errores de certificados SSL
    }
}

# Configuración de contexto de página para Playwright
PLAYWRIGHT_ABORT_REQUEST = lambda request: request.resource_type in ["image", "stylesheet", "font", "media"] if False else False  # Opcional: bloquear recursos pesados

# Enable or disable extensions
# See https://docs.scrapy.org/en/latest/topics/extensions.html
#EXTENSIONS = {
#    "scrapy.extensions.telnet.TelnetConsole": None,
#}

# Configure item pipelines
# See https://docs.scrapy.org/en/latest/topics/item-pipeline.html
#ITEM_PIPELINES = {
#    "scraper_app.pipelines.ScraperAppPipeline": 300,
#}

# Enable and configure the AutoThrottle extension (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/autothrottle.html
AUTOTHROTTLE_ENABLED = True
# The initial download delay
AUTOTHROTTLE_START_DELAY = 0.5
# The maximum download delay to be set in case of high latencies
AUTOTHROTTLE_MAX_DELAY = 2
# The average number of requests Scrapy should be sending in parallel to
# each remote server
AUTOTHROTTLE_TARGET_CONCURRENCY = 2.0
# Enable showing throttling stats for every response received:
AUTOTHROTTLE_DEBUG = False

# Enable and configure HTTP caching (disabled by default)
# See https://docs.scrapy.org/en/latest/topics/downloader-middleware.html#httpcache-middleware-settings
#HTTPCACHE_ENABLED = True
#HTTPCACHE_EXPIRATION_SECS = 0
#HTTPCACHE_DIR = "httpcache"
#HTTPCACHE_IGNORE_HTTP_CODES = []
#HTTPCACHE_STORAGE = "scrapy.extensions.httpcache.FilesystemCacheStorage"

# Set settings whose default value is deprecated to a future-proof value
FEED_EXPORT_ENCODING = "utf-8"




