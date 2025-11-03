import scrapy, pandas as pd, os
from ..settings import BASE_DIR, IS_PROD

class SimpleVariableSpider(scrapy.Spider):
    name = "simple_variable_spider"

    def __init__(self, shard=0, total_shards=1, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shard = int(shard)
        self.total_shards = int(total_shards)
        print(f"[Spider][variable][boot] shard={self.shard} total_shards={self.total_shards}")

    def start_requests(self):
        csv_path = os.path.join(
            BASE_DIR, "data", "input",
            "prod" if IS_PROD else "dev",
            "edaSisPricingInt_variables.csv" if IS_PROD else "edaSisPricingInt_variables2.csv"
        )
        print(f"[Spider][variable][input] csv_path={csv_path}")
        df = pd.read_csv(csv_path)
        total_urls = len(df)
        self.logger.info(f"[Spider][variable] total_urls={total_urls} shard={self.shard}/{self.total_shards}")

        for idx, row in df.iterrows():
            if idx % self.total_shards != self.shard:
                continue
            uses_playwright = False
            collection_hint = str(row.get("Pais", "default")).lower().replace(" ", "_")
            self.logger.info(
                f"[Spider][variable][enqueue] url={row['Link']} pais={row.get('Pais')} "
                f"variable={row.get('Variables')} collection_hint={collection_hint} playwright={uses_playwright}"
            )
            yield scrapy.Request(
                url=row["Link"],
                callback=self.parse,
                errback=self.errback,
                meta={
                    "pais": row.get("Pais"),
                    "variable": row.get("Variables"),
                    "csv_idx": idx
                },
                dont_filter=True
            )

    def parse(self, response):
        self.logger.info(
            f"[Spider][variable][parse] csv_idx={response.meta.get('csv_idx')} url={response.url} pais={response.meta.get('pais')} "
            f"variable={response.meta.get('variable')}"
        )
        yield {
            "url": response.url,
            "html_raw": response.text,
            "pais": response.meta["pais"],
            "variable": response.meta["variable"],
            "csv_idx": response.meta.get("csv_idx")
        }
    
    def errback(self, failure):
        from scrapy.spidermiddlewares.httperror import HttpError
        from twisted.internet.error import TimeoutError, DNSLookupError, ConnectionRefusedError, ConnectionLost
        
        csv_idx = failure.request.meta.get('csv_idx')
        url = failure.request.url
        failure_type = type(failure.value).__name__
        
        print(f"[Spider][variable][errback] csv_idx={csv_idx} failure_type={failure_type} url={url}")
        
        try:
            pais = failure.request.meta.get('pais')
            variable = failure.request.meta.get('variable')
            
            print(f"[Spider][variable][errback] pais={pais} variable={variable}")
            
            # Determinar el tipo de error y el código HTTP si aplica
            error_details = {
                'error_type': failure_type,
                'error_message': str(failure.value)
            }
            
            if failure.check(HttpError):
                response = failure.value.response
                error_details['http_code'] = response.status
                print(f"[Spider][variable][errback] http_code={response.status}")
            elif failure.check(TimeoutError):
                print(f"[Spider][variable][errback] TimeoutError - La petición tardó más de {self.settings.get('DOWNLOAD_TIMEOUT')}s")
            elif failure.check(DNSLookupError):
                print(f"[Spider][variable][errback] DNSLookupError - No se pudo resolver el dominio")
            elif failure.check(ConnectionRefusedError):
                print(f"[Spider][variable][errback] ConnectionRefusedError - Conexión rechazada")
            elif failure.check(ConnectionLost):
                print(f"[Spider][variable][errback] ConnectionLost - Conexión perdida")
            
            # Guardar información del error en MongoDB para análisis posterior
            yield {
                "url": url,
                "html_raw": None,
                "pais": pais,
                "variable": variable,
                "csv_idx": csv_idx,
                "scraping_error": True,  # Flag para identificar errores
                "error_details": error_details
            }
            
        except Exception as e:
            print(f"[Spider][variable][errback][error] {str(e)}")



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