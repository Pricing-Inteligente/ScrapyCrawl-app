# ------------------------------------------------------------
# pipelines.py   (Cleaner + ProductLoader + VariableLoader)
# Con logging descriptivo sin emojis / símbolos Unicode
# ------------------------------------------------------------
import datetime
import re
import unicodedata
from pymongo import MongoClient
from lxml import html
from lxml.html.clean import Cleaner as LxmlCleaner


# ============================================================
# 1. Súper Cleaner
# ============================================================
import re
import unicodedata
from lxml import html
from lxml.html.clean import Cleaner as LxmlCleaner

class CleanRawHtmlPipeline:
    """
    Variante que conserva <script> y comentarios.
    • Quita solo style, svg, iframe, canvas, data-URIs y espacios.
    • Mantiene los <script> y los <!-- comentarios -->.
    """

    print("[Cleaner][LOAD] Class CleanRawHtmlPipeline loaded (scripts y comentarios preservados)")

    # ---------- regex pre-compilados ----------
    # Eliminamos estilos, SVG, iframes, data-URIs y exceso de espacios
    _re_styles_blocks = re.compile(r"<style[\s\S]*?</style>", re.I)
    _re_svg_blocks    = re.compile(r"<svg[\s\S]*?</svg>", re.I)
    _re_iframes       = re.compile(r"<iframe[\s\S]*?</iframe>", re.I)
    _re_data_uri      = re.compile(r'data:image/[^;]+;base64,[^"]+', re.I)
    _re_multi_space   = re.compile(r"\s{2,}")

    # ---------- lxml Cleaner ----------
    _cleaner = LxmlCleaner(
        scripts=False,              
        javascript=False,           
        comments=False,             
        style=True,                 
        inline_style=True,
        links=True,
        frames=True,
        processing_instructions=True,
        safe_attrs_only=False,
        meta=False,
        page_structure=False,
        kill_tags=["svg", "noscript", "iframe", "canvas", "link"],
    )

    def process_item(self, item, spider):
        url = item.get("url")
        raw_html = item.get("html_raw", "")

        print(f"[Cleaner][{spider.name}] Item recibido para limpieza - URL: {url}")

        if not raw_html:
            print(f"[Cleaner][{spider.name}] WARN: html_raw vacío; se devuelve sin cambios")
            return item

        original_len = len(raw_html)

        # 1️⃣ Limpieza inicial por regex (sin eliminar scripts ni comentarios)
        cleaned = self._re_styles_blocks.sub("", raw_html)
        cleaned = self._re_svg_blocks.sub("", cleaned)
        cleaned = self._re_iframes.sub("", cleaned)
        cleaned = self._re_data_uri.sub("", cleaned)
        print(f"[Cleaner][{spider.name}] Paso regex completado "
              f"({original_len:,} -> {len(cleaned):,} chars)")

        # 2️⃣ Limpieza estructural con lxml (manteniendo scripts y comentarios)
        try:
            cleaned = self._cleaner.clean_html(cleaned)
            tree    = html.fromstring(cleaned)
            cleaned = html.tostring(tree, encoding="unicode", method="html")
            print(f"[Cleaner][{spider.name}] lxml.clean_html aplicado correctamente (scripts y comentarios conservados)")
        except Exception as e:
            print(f"[Cleaner][{spider.name}] ERROR lxml.clean_html: {e}")

        # 3️⃣ Post-procesado
        cleaned = self._re_multi_space.sub(" ", cleaned)
        cleaned = unicodedata.normalize("NFKC", cleaned).strip()
        print(f"[Cleaner][{spider.name}] Postprocesado final ({len(cleaned):,} chars)")

        item["html_raw"] = cleaned
        return item


# ============================================================
# 2. Product Loader
# ============================================================
class ProductMongoPipeline:
    """Items del spider simple_product_spider -> MongoDB (MONGO_PRODUCTS_DB)"""

    print("[ProductMongo][LOAD] Class ProductMongoPipeline loaded")

    def open_spider(self, spider):
        if spider.name != "simple_product_spider":
            return

        self.run_ts = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        uri  = spider.settings.get("MONGO_URI")
        db_n = spider.settings.get("MONGO_PRODUCTS_DB")
        db_n = "TEST_raw_productos"

        print(f"[ProductMongo][OPEN] Conectando a MongoDB -> {uri} / {db_n}")
        self.client = MongoClient(uri)
        self.db     = self.client[db_n]

        if spider.settings.getbool("MONGO_RESTART", False):
            print("[ProductMongo][OPEN] MODO RESTART: borrando colecciones")
            for c in self.db.list_collection_names():
                self.db[c].drop()
                print(f"[ProductMongo][OPEN]   Colección borrada: {c}")

    def close_spider(self, spider):
        if spider.name == "simple_product_spider":
            self.client.close()
            print("[ProductMongo][CLOSE] Conexión Mongo cerrada")

    def process_item(self, item, spider):
        if spider.name != "simple_product_spider":
            print(f"[ProductMongo] Item de spider {spider.name} ignorado")
            return item

        col_name = item.get("producto", "default").lower().replace(" ", "_")
        col      = self.db[col_name]

        doc = {
            "fecha_scraping": self.run_ts,
            "producto": item.get("producto"),
            "marca":    item.get("marca"),
            "pais":     item.get("pais"),
            "retail":   item.get("retail"),
            "url":      item.get("url"),
            "data": {"html_raw": item.get("html_raw")},
        }

        print(f"[ProductMongo][{col_name}] Insertando documento")
        col.insert_one(doc)
        print(f"[ProductMongo][{col_name}] Documento insertado "
              f"(html_raw {len(doc['data']['html_raw']):,} chars)")
        return item


# ============================================================
# 3. Variable Loader
# ============================================================
class VariableMongoPipeline:
    """Items del spider simple_variable_spider -> MongoDB (MONGO_VARIABLES_DB)"""

    print("[VariableMongo][LOAD] Class VariableMongoPipeline loaded")

    def open_spider(self, spider):
        if spider.name != "simple_variable_spider":
            return

        self.run_ts = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        uri  = spider.settings.get("MONGO_URI")
        db_n = spider.settings.get("MONGO_VARIABLES_DB")

        print(f"[VariableMongo][OPEN] Conectando a MongoDB -> {uri} / {db_n}")
        self.client = MongoClient(uri)
        self.db     = self.client[db_n]

        if spider.settings.getbool("MONGO_RESTART", False):
            print("[VariableMongo][OPEN] MODO RESTART: borrando colecciones")
            for c in self.db.list_collection_names():
                self.db[c].drop()
                print(f"[VariableMongo][OPEN]   Colección borrada: {c}")

    def close_spider(self, spider):
        if spider.name == "simple_variable_spider":
            self.client.close()
            print("[VariableMongo][CLOSE] Conexión Mongo cerrada")

    def process_item(self, item, spider):
        if spider.name != "simple_variable_spider":
            print(f"[VariableMongo] Item de spider {spider.name} ignorado")
            return item

        col_name = item.get("pais", "default").lower().replace(" ", "_")
        col      = self.db[col_name]

        doc = {
            "fecha_scraping": self.run_ts,
            "variable": item.get("variable"),
            "pais":     item.get("pais"),
            "url":      item.get("url"),
            "data": {"html_raw": item.get("html_raw")},
        }

        print(f"[VariableMongo][{col_name}] Insertando documento")
        col.insert_one(doc)
        print(f"[VariableMongo][{col_name}] Documento insertado "
              f"(html_raw {len(doc['data']['html_raw']):,} chars)")
        return item