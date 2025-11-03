import scrapy, pandas as pd, os
from ..settings import BASE_DIR, IS_PROD
from scrapy_playwright.page import PageMethod

class SimpleProductSpider(scrapy.Spider):
    name = "simple_product_spider"

    def __init__(self, shard=0, total_shards=1, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shard = int(shard)
        self.total_shards = int(total_shards)
        print(f"[Spider][product][boot] shard={self.shard} total_shards={self.total_shards}")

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
        
        # Obtener retailers únicos y ordenarlos (consistencia entre workers)
        unique_retailers = sorted(df['Retail'].unique())
        print(f"[Spider][product] Total retailers en CSV: {len(unique_retailers)}")
        
        # Calcular qué retailers procesa este shard
        my_retailers = [
            retail for idx, retail in enumerate(unique_retailers)
            if idx % self.total_shards == self.shard
        ]
        
        print(f"[Spider][product] Shard {self.shard}/{self.total_shards} procesará {len(my_retailers)} retailers:")
        print(f"[Spider][product] Retailers asignados: {my_retailers}")
        
        # Filtrar DataFrame solo por mis retailers
        df = df[df['Retail'].isin(my_retailers)]
        print(f"[Spider][product] Procesando {len(df)} URLs de {len(my_retailers)} retailers")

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
                        'playwright_page_goto_kwargs': {
                            'wait_until': 'domcontentloaded',  # Más rápido que 'load', solo espera el DOM
                            'timeout': 600000,  # 10 minutos para casos muy lentos
                        },
                        'playwright_page_methods': [
                            # 1. Esperar a que la red esté inactiva (contenido dinámico cargado)
                            PageMethod('wait_for_load_state', 'networkidle', timeout=600000),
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
        from scrapy.exceptions import IgnoreRequest
        
        # Importar TimeoutError de Playwright si está disponible
        try:
            from playwright._impl._errors import TimeoutError as PlaywrightTimeoutError
        except ImportError:
            PlaywrightTimeoutError = None
        
        csv_idx = failure.request.meta.get('csv_idx')
        url = failure.request.url
        failure_type = type(failure.value).__name__
        
        print(f"[Spider][product][errback] ====== ERROR CAPTURADO ======")
        print(f"[Spider][product][errback] csv_idx={csv_idx} failure_type={failure_type}")
        print(f"[Spider][product][errback] url={url}")
        
        try:
            retail = failure.request.meta.get('retail')
            pais = failure.request.meta.get('pais')
            producto = failure.request.meta.get('producto')
            marca = failure.request.meta.get('marca')
            
            print(f"[Spider][product][errback] retail={retail} pais={pais} producto={producto} marca={marca}")
            
            # Construir mensaje de error detallado para guardar en html_raw
            error_message = f"ERROR: {failure_type}\n"
            error_message += f"URL: {url}\n"
            error_message += f"Retail: {retail}\n"
            error_message += f"Producto: {producto}\n"
            error_message += f"Marca: {marca}\n"
            error_message += f"País: {pais}\n"
            error_message += f"CSV Index: {csv_idx}\n"
            error_message += f"Timestamp: {failure.request.meta.get('download_latency', 'N/A')}\n"
            error_message += "\n--- Detalles del Error ---\n"
            
            if failure.check(HttpError):
                response = failure.value.response
                error_message += f"HTTP Status: {response.status}\n"
                error_message += f"HTTP Reason: {response.reason if hasattr(response, 'reason') else 'N/A'}\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] HttpError - Status={response.status} Reason={response.reason if hasattr(response, 'reason') else 'N/A'}")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            elif PlaywrightTimeoutError and failure.check(PlaywrightTimeoutError):
                timeout = self.settings.get('PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT', 600000) / 1000
                error_message += f"Playwright Timeout después de {timeout} segundos (10 minutos)\n"
                error_message += f"El navegador no pudo cargar la página completamente\n"
                error_message += f"Evento esperado: domcontentloaded + networkidle\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] PlaywrightTimeoutError - Timeout={timeout}s (10 min)")
                print(f"[Spider][product][errback] Página no cargó completamente (domcontentloaded/networkidle)")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            elif failure.check(IgnoreRequest):
                error_message += "Bloqueado por robots.txt del sitio\n"
                error_message += f"Scrapy respeta ROBOTSTXT_OBEY=True\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] IgnoreRequest - Bloqueado por robots.txt")
                print(f"[Spider][product][errback] Para desactivar: cambiar ROBOTSTXT_OBEY=False en settings.py")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            elif failure.check(TimeoutError):
                timeout = self.settings.get('DOWNLOAD_TIMEOUT')
                error_message += f"Timeout después de {timeout} segundos\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] TimeoutError - Timeout={timeout}s")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            elif failure.check(DNSLookupError):
                error_message += "No se pudo resolver el dominio DNS\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] DNSLookupError - Domain lookup failed")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            elif failure.check(ConnectionRefusedError):
                error_message += "Conexión rechazada por el servidor\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] ConnectionRefusedError - Server refused connection")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            elif failure.check(ConnectionLost):
                error_message += "Conexión perdida durante la petición\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] ConnectionLost - Connection lost during request")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            else:
                error_message += f"Tipo de error no categorizado: {failure_type}\n"
                error_message += f"Message: {str(failure.value)}\n"
                print(f"[Spider][product][errback] Unknown error type: {failure_type}")
                print(f"[Spider][product][errback] Full error: {str(failure.value)}")
            
            # Agregar traceback si está disponible
            if hasattr(failure, 'getTraceback'):
                error_message += f"\n--- Traceback ---\n{failure.getTraceback()}\n"
                print(f"[Spider][product][errback] Traceback available in error message")
            
            print(f"[Spider][product][errback] ============================")
            
            # Crear item NORMAL con error en html_raw (misma estructura que éxito)
            yield {
                "url": url,
                "html_raw": error_message,  # Error como string detallado
                "pais": pais,
                "retail": retail,
                "producto": producto,
                "marca": marca,
                "csv_idx": csv_idx
            }
            
        except Exception as e:
            print(f"[Spider][product][errback][EXCEPTION] Error procesando errback: {str(e)}")
            import traceback
            print(f"[Spider][product][errback][EXCEPTION] {traceback.format_exc()}")