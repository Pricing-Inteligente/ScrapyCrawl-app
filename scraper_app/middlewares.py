# middlewares/dynamic_page_mw.py
import random, os
from scrapy import signals 
from scrapy.http import HtmlResponse, Request, Response
from .utils import downloader_helpers as H

class DynamicPageMiddleware:
    def __init__(self, crawler):
        self.crawler = crawler
        self.counter  = 1
        self.project_dir = crawler.settings["BASE_DIR"]  # o similar

    @classmethod
    def from_crawler(cls, crawler):
        mw = cls(crawler)
        crawler.signals.connect(mw.spider_opened, signal=signals.spider_opened)
        return mw

    def spider_opened(self, spider):
        spider.logger.info("[MW] DynamicPageMiddleware ON")

    # ------------- request: añadir UA al vuelo -------------
    def process_request(self, request, spider):
        # solo si no viene definido
        if "User-Agent" not in request.headers:
            request.headers["User-Agent"] = random.choice(H.USER_AGENTS)
        return None  # seguir su curso

    # ------------- response: decide si hacer fallback -------------
    def process_response(self, request, response, spider):
        # Solo HTML válidos:
        if not response.headers.get("Content-Type", b"").startswith(b"text/html"):
            return response

        # ¿necesita Selenium?
        if (
            response.status != 200 or
            H.estructura_incompleta(response) or
            H.contenido_muy_corto(response) or
            H.pagina_con_render_dinamico(response)
        ):
            spider.logger.warning(f"[MW] Fallback por status/estructura: {request.url}")
            ok = H.run_selenium_fallback(
                    request.url,
                    request.meta.get("captcha_tipo","no"),
                    self.counter,
                    self.project_dir,
                    spider.logger
                 )
            self.counter += 1
            # Devuelvo el mismo response (o puedes devolver HtmlResponse vacío)
            return response

        # Captcha check
        detect, tipo = H.detectar_captcha(response.text, request.meta.get("captcha_tipo","no"))
        if detect:
            spider.logger.warning(f"[MW] Captcha {tipo} detectado. Usando Selenium para {request.url}")
            ok = H.run_selenium_fallback(
                    request.url, tipo,
                    self.counter, self.project_dir, spider.logger
                 )
            self.counter += 1
            return response

        return response  # todo ok