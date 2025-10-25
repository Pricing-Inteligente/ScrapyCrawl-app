import scrapy, pandas as pd, os
from ..settings import BASE_DIR, IS_PROD

class SimpleVariableSpider(scrapy.Spider):
    name = "simple_variable_spider"

    def __init__(self, shard=0, total_shards=1, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shard = int(shard)
        self.total_shards = int(total_shards)

    def start_requests(self):
        csv_path = os.path.join(
            BASE_DIR, "data", "input",
            "prod" if IS_PROD else "dev",
            "edaSisPricingInt_variables.csv" if IS_PROD else "edaSisPricingInt_variables2.csv"
        )
        df = pd.read_csv(csv_path)
        total_urls = len(df)
        self.logger.info(f"[Spider] Total Variables URLs={total_urls} | Shard {self.shard}/{self.total_shards}")

        for idx, row in df.iterrows():
            if idx % self.total_shards != self.shard:
                continue
            yield scrapy.Request(
                url=row["Link"],
                callback=self.parse,
                meta={
                    "pais": row.get("Pais"),
                    "variable": row.get("Variables"),
                },
                dont_filter=True
            )

    def parse(self, response):
        self.logger.info(f"[Spider] Procesando Variable: {response.url}")
        yield {
            "url": response.url,
            "html_raw": response.text,
            "pais": response.meta["pais"],
            "variable": response.meta["variable"]
        }


# CREATE TABLE productos (
#     id SERIAL PRIMARY KEY,
#     producto VARCHAR(255),
#     marca VARCHAR(255),
#     pais VARCHAR(100),
#     retail VARCHAR(255),
#     url TEXT
# );

# CREATE TABLE precios (
#     id SERIAL PRIMARY KEY,
#     producto_id INT REFERENCES productos(id),
#     fecha_limpieza DATE,
#     cantidad DECIMAL(10,2),
#     unidad VARCHAR(50),
#     precio DECIMAL(10,2),
#     precio_descuento DECIMAL(10,2),
#     precioxunidad DECIMAL(10,2)
# );