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
        from scrapy.exceptions import IgnoreRequest
        
        csv_idx = failure.request.meta.get('csv_idx')
        url = failure.request.url
        failure_type = type(failure.value).__name__
        
        print(f"[Spider][variable][errback] ====== ERROR CAPTURADO ======")
        print(f"[Spider][variable][errback] csv_idx={csv_idx} failure_type={failure_type}")
        print(f"[Spider][variable][errback] url={url}")
        
        try:
            pais = failure.request.meta.get('pais')
            variable = failure.request.meta.get('variable')
            
            print(f"[Spider][variable][errback] pais={pais} variable={variable}")
            
            # Construir mensaje de error detallado para guardar en html_raw
            error_message = f"ERROR: {failure_type}\n"
            error_message += f"URL: {url}\n"
            error_message += f"Variable: {variable}\n"
            error_message += f"País: {pais}\n"
            error_message += f"CSV Index: {csv_idx}\n"
            error_message += f"Timestamp: {failure.request.meta.get('download_latency', 'N/A')}\n"
            error_message += "\n--- Detalles del Error ---\n"
            
            if failure.check(HttpError):
                response = failure.value.response
                error_message += f"HTTP Status: {response.status}\n"
                error_message += f"HTTP Reason: {response.reason if hasattr(response, 'reason') else 'N/A'}\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] HttpError - Status={response.status} Reason={response.reason if hasattr(response, 'reason') else 'N/A'}")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            elif failure.check(IgnoreRequest):
                error_message += "Bloqueado por robots.txt del sitio\n"
                error_message += f"Scrapy respeta ROBOTSTXT_OBEY=True\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] IgnoreRequest - Bloqueado por robots.txt")
                print(f"[Spider][variable][errback] Para desactivar: cambiar ROBOTSTXT_OBEY=False en settings.py")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            elif failure.check(TimeoutError):
                timeout = self.settings.get('DOWNLOAD_TIMEOUT')
                error_message += f"Timeout después de {timeout} segundos\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] TimeoutError - Timeout={timeout}s")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            elif failure.check(DNSLookupError):
                error_message += "No se pudo resolver el dominio DNS\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] DNSLookupError - Domain lookup failed")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            elif failure.check(ConnectionRefusedError):
                error_message += "Conexión rechazada por el servidor\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] ConnectionRefusedError - Server refused connection")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            elif failure.check(ConnectionLost):
                error_message += "Conexión perdida durante la petición\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] ConnectionLost - Connection lost during request")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            else:
                error_message += f"Tipo de error no categorizado: {failure_type}\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][variable][errback] Unknown error type: {failure_type}")
                print(f"[Spider][variable][errback] Full error: {str(failure.value)}")
            
            # Agregar traceback si está disponible
            if hasattr(failure, 'getTraceback'):
                error_message += f"\n--- Traceback ---\n{failure.getTraceback()}\n"
                print(f"[Spider][variable][errback] Traceback available in error message")
            
            print(f"[Spider][variable][errback] ============================")
            
            # Crear item NORMAL con error en html_raw (misma estructura que éxito)
            yield {
                "url": url,
                "html_raw": error_message,  # Error como string detallado
                "pais": pais,
                "variable": variable,
                "csv_idx": csv_idx
            }
            
        except Exception as e:
            print(f"[Spider][variable][errback][EXCEPTION] Error procesando errback: {str(e)}")
            import traceback
            print(f"[Spider][variable][errback][EXCEPTION] {traceback.format_exc()}")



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