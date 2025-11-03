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

        print(f"[Cleaner][{spider.name}] Item recibido para limpieza | url={url}")

        if not raw_html:
            print(f"[Cleaner][{spider.name}] WARN: html_raw vacío; se devuelve sin cambios")
            return item

        original_len = len(raw_html)

        # 1️⃣ Limpieza inicial por regex (sin eliminar scripts ni comentarios)
        cleaned = self._re_styles_blocks.sub("", raw_html)
        cleaned = self._re_svg_blocks.sub("", cleaned)
        cleaned = self._re_iframes.sub("", cleaned)
        cleaned = self._re_data_uri.sub("", cleaned)
        print(f"[Cleaner][{spider.name}] [regex] ({original_len:,} -> {len(cleaned):,} chars)")

        # 2️⃣ Limpieza estructural con lxml (manteniendo scripts y comentarios)
        try:
            cleaned = self._cleaner.clean_html(cleaned)
            tree    = html.fromstring(cleaned)
            cleaned = html.tostring(tree, encoding="unicode", method="html")
            print(f"[Cleaner][{spider.name}] [lxml.clean_html] aplicado (scripts y comentarios conservados)")
        except Exception as e:
            print(f"[Cleaner][{spider.name}] ERROR lxml.clean_html: {e}")

        # 3️⃣ Post-procesado
        cleaned = self._re_multi_space.sub(" ", cleaned)
        cleaned = unicodedata.normalize("NFKC", cleaned).strip()
        print(f"[Cleaner][{spider.name}] [post] longitud_final={len(cleaned):,}")

        item["html_raw"] = cleaned
        return item


# ============================================================
# 2. Product Loader - RETAIL-BASED DATABASE STRUCTURE
# ============================================================
class ProductMongoPipeline:
    """
    Items del spider simple_product_spider -> MongoDB
    Nueva estructura: Una BD por retail, colecciones por producto
    """

    print("[ProductMongo][LOAD] Class ProductMongoPipeline loaded (retail-based DB structure)")

    def open_spider(self, spider):
        if spider.name != "simple_product_spider":
            return

        self.run_ts = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        self.uri = spider.settings.get("MONGO_URI")
        self.mongo_restart = spider.settings.getbool("MONGO_RESTART", False)
        self.is_prod = spider.settings.getbool("IS_PROD", False)
        
        print(f"[ProductMongo][OPEN] Conectando a MongoDB | uri={self.uri}")
        self.client = MongoClient(self.uri)
        
        # Cache para BDs ya procesadas (evitar borrar múltiples veces)
        self.processed_dbs = set()
        
        print("[ProductMongo][OPEN] Estructura: BD por retail, colecciones por producto")

    def close_spider(self, spider):
        if spider.name == "simple_product_spider":
            self.client.close()
            print("[ProductMongo][CLOSE] Conexión Mongo cerrada")

    def _normalize_name(self, name):
        """Normaliza nombre para usar como BD o colección"""
        if not name:
            return "default"
        # Convertir a minúsculas, reemplazar espacios y caracteres especiales
        normalized = name.lower()
        normalized = normalized.replace(" ", "_")
        normalized = normalized.replace(".", "_")
        normalized = normalized.replace("-", "_")
        # Remover caracteres no permitidos en nombres de MongoDB
        normalized = re.sub(r'[^a-z0-9_]', '', normalized)
        return normalized if normalized else "default"

    def process_item(self, item, spider):
        if spider.name != "simple_product_spider":
            print(f"[ProductMongo] Item ignorado | spider={spider.name}")
            return item

        # Obtener retail y producto del item
        retail = item.get("retail", "default")
        producto = item.get("producto", "default")
        
        # Normalizar nombres
        db_name = self._normalize_name(retail)
        col_name = self._normalize_name(producto)
        
        # Agregar prefijo según ambiente
        if self.is_prod:
            db_name = f"raw_productos_playwright_{db_name}"
        else:
            db_name = f"TEST_raw_productos_playwright_{db_name}"
        
        # Conectar a la BD del retail
        db = self.client[db_name]
        
        # MODO RESTART: borrar colecciones solo la primera vez que se procesa esta BD
        if self.mongo_restart and db_name not in self.processed_dbs:
            print(f"[ProductMongo][RESTART] Borrando colecciones en DB={db_name}")
            for c in db.list_collection_names():
                db[c].drop()
                print(f"[ProductMongo][RESTART] [drop] db={db_name} coleccion={c}")
            self.processed_dbs.add(db_name)
        
        # Obtener colección del producto
        col = db[col_name]

        # Crear documento
        doc = {
            "fecha_scraping": self.run_ts,
            "producto": producto,
            "marca":    item.get("marca"),
            "pais":     item.get("pais"),
            "retail":   retail,
            "url":      item.get("url"),
            "data": {"html_raw": item.get("html_raw")},
        }
        
        # Guardar información de errores si existe
        if item.get("scraping_error"):
            doc["scraping_error"] = True
            doc["error_details"] = item.get("error_details", {})

        csv_idx = item.get('csv_idx', 'N/A')
        print(
            f"[ProductMongo][insert] csv_idx={csv_idx} db={db_name} coleccion={col_name} "
            f"retail={retail} producto={producto} marca={doc['marca']} pais={doc['pais']}" 
        )
        print(f"[ProductMongo][insert] url={doc['url']} html_len={len(doc.get('data', {}).get('html_raw', '')):,}")
        
        col.insert_one(doc)
        print(f"[ProductMongo][insert] ok _ts={self.run_ts}")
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

        print(f"[VariableMongo][OPEN] Conectando a MongoDB | uri={uri} db={db_n}")
        self.client = MongoClient(uri)
        self.db     = self.client[db_n]

        if spider.settings.getbool("MONGO_RESTART", False):
            print("[VariableMongo][OPEN] MODO RESTART: borrando colecciones")
            for c in self.db.list_collection_names():
                self.db[c].drop()
                print(f"[VariableMongo][OPEN] [drop] coleccion={c}")

    def close_spider(self, spider):
        if spider.name == "simple_variable_spider":
            self.client.close()
            print("[VariableMongo][CLOSE] Conexión Mongo cerrada")

    def process_item(self, item, spider):
        if spider.name != "simple_variable_spider":
            print(f"[VariableMongo] Item ignorado | spider={spider.name}")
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

        print(
            f"[VariableMongo][insert] db={self.db.name} coleccion={col_name} "
            f"variable={doc['variable']} pais={doc['pais']}"
        )
        print(f"[VariableMongo][insert] url={doc['url']} html_len={len(doc['data']['html_raw']):,}")
        col.insert_one(doc)
        print(f"[VariableMongo][insert] ok _ts={self.run_ts}")
        return item