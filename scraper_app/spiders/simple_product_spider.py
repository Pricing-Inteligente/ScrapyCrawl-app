import scrapy, pandas as pd, os
from ..settings import BASE_DIR, IS_PROD           # ya lo tenías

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
                    "pais": row.get("Pais"),
                    "retail": row.get("Retail"),
                    "producto": row.get("Producto"),
                    "marca": row.get("Nombre marca"),
                    "captcha_tipo": row.get("Captcha", "no")  # si lo tienes en CSV
                },
                dont_filter=True       # opcional
            )

    def parse(self, response):
        self.logger.info(f"[Spider] Procesando: {response.url}")
        yield {
            "url": response.url,
            "html_raw": response.text,    # ya nos llegó 'limpio' o con fallback aplicado
            "pais":   response.meta["pais"],
            "retail": response.meta["retail"],
            "producto": response.meta["producto"],
            "marca": response.meta["marca"]
        }