import scrapy, pandas as pd, os
from ..settings import BASE_DIR, IS_PROD
from scrapy_playwright.page import PageMethod

class SimpleProductSpider(scrapy.Spider):
    name = "simple_product_spider"

    def __init__(self, retailers="all", *args, **kwargs):
        super().__init__(*args, **kwargs)
        # retailers is comma-separated string like "Chedraui,Walmart" or "all"
        self.retailers = retailers.split(",") if retailers != "all" else None
        print(f"[Spider][product][boot] retailers={self.retailers if self.retailers else 'all'}")

    def start_requests(self):
        csv_path = os.path.join(
            BASE_DIR, "data", "input",
            "prod" if IS_PROD else "dev",
            "edaSisPricingInt.csv" if IS_PROD else "edaSisPricingInt2.csv"
        )
        print(f"[Spider][product][input] csv_path={csv_path}")
        df = pd.read_csv(csv_path)
        total_urls = len(df)
        print(f"[Spider][product] total_urls_in_csv={total_urls}")
        
        # Filter by retailers if specified
        if self.retailers:
            df = df[df['Retail'].isin(self.retailers)]
            print(f"[Spider][product][filter] Filtered to {len(df)} URLs for retailers: {self.retailers}")
        else:
            print(f"[Spider][product][filter] Processing all retailers ({total_urls} URLs)")

        for idx, row in df.iterrows():
            try:
                
                # Validar que las columnas requeridas existan
                required_fields = ['URL', 'Retail', 'Pais', 'Producto', 'Nombre marca']
                missing_fields = [field for field in required_fields if field not in row or pd.isna(row[field])]
                if missing_fields:
                    print(f"[Spider][product][error] idx={idx} faltan_campos={missing_fields}")
                    continue
                
                uses_playwright = True
                collection_hint = str(row.get("Producto", "default")).lower().replace(" ", "_")
                print(
                    f"[Spider][product][enqueue] csv_idx={idx} url={row['URL']} retail={row.get('Retail')} pais={row.get('Pais')} "
                    f"producto={row.get('Producto')} marca={row.get('Nombre marca')} "
                    f"collection_hint={collection_hint} playwright={uses_playwright}"
                )
                yield scrapy.Request(
                    url=row["URL"],
                    callback=self.parse,
                    errback=self.errback,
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
                        "captcha_tipo": row.get("Captcha", "no"),
                        "csv_idx": idx  # Agregar índice para debug
                    },
                    dont_filter=True
                )
            except Exception as e:
                print(f"[Spider][product][error] idx={idx} excepcion={str(e)}")
                continue

    def parse(self, response):
        try:
            print(
                f"[Spider][product][parse] csv_idx={response.meta.get('csv_idx')} url={response.url} retail={response.meta.get('retail')} "
                f"pais={response.meta.get('pais')} producto={response.meta.get('producto')} marca={response.meta.get('marca')}"
            )
            print(f"[Spider][product][parse] html_len={len(response.text):,} playwright=True")
            yield {
                "url": response.url,
                "html_raw": response.text,    # HTML renderizado con contenido dinámico gracias a Playwright
                "pais":   response.meta["pais"],
                "retail": response.meta["retail"],
                "producto": response.meta["producto"],
                "marca": response.meta["marca"],
                "csv_idx": response.meta.get("csv_idx")
            }
        except Exception as e:
            print(f"[Spider][product][parse][error] url={response.url} error={str(e)}")
    
    def errback(self, failure):
        from scrapy.spidermiddlewares.httperror import HttpError
        from twisted.internet.error import TimeoutError, DNSLookupError, ConnectionRefusedError, ConnectionLost
        
        csv_idx = failure.request.meta.get('csv_idx')
        url = failure.request.url
        failure_type = type(failure.value).__name__
        
        print(f"[Spider][product][errback] csv_idx={csv_idx} failure_type={failure_type} url={url}")
        
        try:
            retail = failure.request.meta.get('retail')
            pais = failure.request.meta.get('pais')
            producto = failure.request.meta.get('producto')
            marca = failure.request.meta.get('marca')
            
            print(f"[Spider][product][errback] retail={retail} pais={pais} producto={producto}")
            
            # Determinar el tipo de error y el código HTTP si aplica
            error_details = {
                'error_type': failure_type,
                'error_message': str(failure.value)
            }
            
            if failure.check(HttpError):
                response = failure.value.response
                error_details['http_code'] = response.status
                print(f"[Spider][product][errback] http_code={response.status}")
            elif failure.check(TimeoutError):
                print(f"[Spider][product][errback] TimeoutError - La petición tardó más de {self.settings.get('DOWNLOAD_TIMEOUT')}s")
            elif failure.check(DNSLookupError):
                print(f"[Spider][product][errback] DNSLookupError - No se pudo resolver el dominio")
            elif failure.check(ConnectionRefusedError):
                print(f"[Spider][product][errback] ConnectionRefusedError - Conexión rechazada")
            elif failure.check(ConnectionLost):
                print(f"[Spider][product][errback] ConnectionLost - Conexión perdida")
            
            # Guardar información del error en MongoDB para análisis posterior
            yield {
                "url": url,
                "html_raw": None,
                "pais": pais,
                "retail": retail,
                "producto": producto,
                "marca": marca,
                "csv_idx": csv_idx,
                "scraping_error": True,  # Flag para identificar errores
                "error_details": error_details
            }
            
        except Exception as e:
            print(f"[Spider][product][errback][error] {str(e)}")