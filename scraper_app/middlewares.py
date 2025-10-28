"""
Middlewares personalizados para el scraper.

Este archivo contiene middlewares opcionales que pueden ser activados
en settings.py según sea necesario.
"""

from scrapy import signals
import logging

logger = logging.getLogger(__name__)


class PlaywrightDynamicContentMiddleware:
    """
    Middleware opcional para monitorear y loggear el comportamiento de Playwright.
    
    Este middleware es informativo y puede ser usado para:
    - Trackear qué requests usan Playwright
    - Loggear tiempos de carga
    - Manejar errores específicos de Playwright
    - Agregar lógica personalizada antes/después de Playwright
    
    Para activarlo, agregar a settings.py:
    DOWNLOADER_MIDDLEWARES = {
        "scraper_app.middlewares.PlaywrightDynamicContentMiddleware": 585,
    }
    """

    @classmethod
    def from_crawler(cls, crawler):
        middleware = cls()
        crawler.signals.connect(middleware.spider_opened, signal=signals.spider_opened)
        crawler.signals.connect(middleware.spider_closed, signal=signals.spider_closed)
        return middleware

    def spider_opened(self, spider):
        logger.info(f"[PlaywrightMiddleware] Spider abierto: {spider.name}")
        self.playwright_requests = 0
        self.regular_requests = 0

    def spider_closed(self, spider):
        logger.info(f"[PlaywrightMiddleware] Spider cerrado: {spider.name}")
        logger.info(f"[PlaywrightMiddleware] Requests con Playwright: {self.playwright_requests}")
        logger.info(f"[PlaywrightMiddleware] Requests regulares: {self.regular_requests}")

    def process_request(self, request, spider):
        """
        Se ejecuta antes de que Scrapy procese el request.
        Aquí podemos loggear o modificar el comportamiento.
        """
        if request.meta.get('playwright'):
            self.playwright_requests += 1
            logger.debug(f"[PlaywrightMiddleware] Request con Playwright: {request.url}")
        else:
            self.regular_requests += 1
        
        # Retornar None para que Scrapy continúe procesando normalmente
        return None

    def process_response(self, request, response, spider):
        """
        Se ejecuta después de recibir la respuesta.
        Aquí podemos validar o loggear información del response.
        """
        if request.meta.get('playwright'):
            logger.debug(
                f"[PlaywrightMiddleware] Response recibido de Playwright: "
                f"{response.url} | Status: {response.status} | "
                f"HTML length: {len(response.text):,} chars"
            )
        
        return response

    def process_exception(self, request, exception, spider):
        """
        Se ejecuta cuando ocurre una excepción durante el scraping.
        Útil para manejar errores específicos de Playwright.
        """
        if request.meta.get('playwright'):
            logger.error(
                f"[PlaywrightMiddleware] Error en request con Playwright: "
                f"{request.url} | Error: {exception}"
            )
        
        # Retornar None para que Scrapy maneje la excepción normalmente
        return None


class ScraperAppSpiderMiddleware:
    """
    Middleware de Spider estándar.
    
    Este es un template básico que puede ser extendido según las necesidades.
    """

    @classmethod
    def from_crawler(cls, crawler):
        s = cls()
        crawler.signals.connect(s.spider_opened, signal=signals.spider_opened)
        return s

    def process_spider_input(self, response, spider):
        # Se ejecuta para cada response que pasa por el spider
        return None

    def process_spider_output(self, response, result, spider):
        # Se ejecuta con los resultados devueltos por el spider
        for i in result:
            yield i

    def process_spider_exception(self, response, exception, spider):
        # Se ejecuta cuando un callback del spider lanza una excepción
        pass

    def spider_opened(self, spider):
        logger.info(f"Spider opened: {spider.name}")

