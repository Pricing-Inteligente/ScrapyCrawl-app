import scrapy, pandas as pd, os
from ..settings import BASE_DIR, IS_PROD
from scrapy_playwright.page import PageMethod

class SimpleProductSpider(scrapy.Spider):
    name = "simple_product_spider"

    def __init__(self, shard=0, total_shards=1, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shard = int(shard)
        self.total_shards = int(total_shards)

    def start_requests(self):
        csv_path = os.path.join(
            BASE_DIR, "data", "input",
            "prod" if IS_PROD else "dev",
            "edaSisPricingInt.csv" if IS_PROD else "edaSisPricingInt2.csv"
        )
        df = pd.read_csv(csv_path)
        total_urls = len(df)
        self.logger.info(f"[Spider] Total URLs={total_urls} | Shard {self.shard}/{self.total_shards}")

        for idx, row in df.iterrows():
            if idx % self.total_shards != self.shard:
                continue
            yield scrapy.Request(
                url=row["URL"],
                callback=self.parse,
                meta={
                    # ========== Playwright Configuration ==========
                    'playwright': True,
                    'playwright_include_page': False,  # No pasar el objeto page al callback
                    'playwright_page_methods': [
                        # 1. Esperar a que la red esté inactiva (contenido dinámico cargado)
                        PageMethod('wait_for_load_state', 'networkidle'),
                        # 2. Scroll progresivo para activar lazy loading
                        PageMethod('evaluate', 'window.scrollTo(0, document.body.scrollHeight / 4)'),
                        PageMethod('wait_for_timeout', 800),
                        PageMethod('evaluate', 'window.scrollTo(0, document.body.scrollHeight / 2)'),
                        PageMethod('wait_for_timeout', 800),
                        PageMethod('evaluate', 'window.scrollTo(0, document.body.scrollHeight * 3 / 4)'),
                        PageMethod('wait_for_timeout', 800),
                        PageMethod('evaluate', 'window.scrollTo(0, document.body.scrollHeight)'),
                        # 3. Espera final para que se cargue contenido adicional
                        PageMethod('wait_for_timeout', 2000),
                        # 4. Volver arriba para capturar todo el contenido
                        PageMethod('evaluate', 'window.scrollTo(0, 0)'),
                        PageMethod('wait_for_timeout', 500),
                    ],
                    # ========== Metadata del producto ==========
                    "pais": row.get("Pais"),
                    "retail": row.get("Retail"),
                    "producto": row.get("Producto"),
                    "marca": row.get("Nombre marca"),
                    "captcha_tipo": row.get("Captcha", "no")
                },
                dont_filter=True
            )

    def parse(self, response):
        self.logger.info(f"[Spider] Procesando: {response.url}")
        self.logger.info(f"[Spider] HTML length: {len(response.text):,} chars (con Playwright)")
        yield {
            "url": response.url,
            "html_raw": response.text,    # HTML renderizado con contenido dinámico gracias a Playwright
            "pais":   response.meta["pais"],
            "retail": response.meta["retail"],
            "producto": response.meta["producto"],
            "marca": response.meta["marca"]
        }