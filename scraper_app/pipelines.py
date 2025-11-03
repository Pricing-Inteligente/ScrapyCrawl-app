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

        # 1️⃣ Extraer el <body> completo (eliminar <head>, <html>, etc.)
        try:
            tree = html.fromstring(raw_html)
            body = tree.find('.//body')
            
            if body is not None:
                # Extraer el body CON su etiqueta y atributos incluidos
                # Resultado: <body ...atributos...>contenido</body>
                cleaned = html.tostring(body, encoding="unicode", method="html")
                print(f"[Cleaner][{spider.name}] [extract_body] Extraído <body> con etiqueta ({original_len:,} -> {len(cleaned):,} chars)")
            else:
                # Si no hay body, usar el HTML completo
                cleaned = raw_html
                print(f"[Cleaner][{spider.name}] WARN: No se encontró <body>, usando HTML completo")
        except Exception as e:
            print(f"[Cleaner][{spider.name}] ERROR extrayendo body: {e}, usando HTML original")
            cleaned = raw_html

        # 2️⃣ Limpieza por regex (estilos, SVG, iframes, data-URIs)
        cleaned = self._re_styles_blocks.sub("", cleaned)
        cleaned = self._re_svg_blocks.sub("", cleaned)
        cleaned = self._re_iframes.sub("", cleaned)
        cleaned = self._re_data_uri.sub("", cleaned)
        print(f"[Cleaner][{spider.name}] [regex] limpieza aplicada")

        # 3️⃣ Limpieza estructural con lxml (manteniendo scripts y comentarios)
        # NOTA: NO volver a parsear con fromstring() porque elimina el <body>
        try:
            cleaned = self._cleaner.clean_html(cleaned)
            print(f"[Cleaner][{spider.name}] [lxml.clean_html] aplicado (manteniendo <body>)")
        except Exception as e:
            print(f"[Cleaner][{spider.name}] ERROR lxml.clean_html: {e}")

        # 4️⃣ Post-procesado
        cleaned = self._re_multi_space.sub(" ", cleaned)
        cleaned = unicodedata.normalize("NFKC", cleaned).strip()
        print(f"[Cleaner][{spider.name}] [post] longitud_final={len(cleaned):,}")

        item["html_raw"] = cleaned
        return item


# ============================================================
# 2. Product Loader - RETAIL-BASED COLLECTION STRUCTURE
# ============================================================
class ProductMongoPipeline:
    """
    Items del spider simple_product_spider -> MongoDB
    Estructura: BD fija, colecciones por retail
    NOTA: Limpieza de BD se hace en el DAG, no en el pipeline
    """

    print("[ProductMongo][LOAD] Class ProductMongoPipeline loaded (BD fija, colecciones por retail)")

    def open_spider(self, spider):
        if spider.name != "simple_product_spider":
            return

        self.run_ts = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        self.uri = spider.settings.get("MONGO_URI")
        self.is_prod = spider.settings.getbool("IS_PROD", False)
        
        print(f"[ProductMongo][OPEN] Conectando a MongoDB | uri={self.uri}")
        self.client = MongoClient(self.uri)
        
        print("[ProductMongo][OPEN] Estructura: BD fija, colecciones por retail")
        print("[ProductMongo][OPEN] NOTA: Limpieza de BD se hace en DAG, no aquí")

    def close_spider(self, spider):
        if spider.name == "simple_product_spider":
            self.client.close()
            print("[ProductMongo][CLOSE] Conexión Mongo cerrada")

    def _normalize_name(self, name):
        """
        Normalización mínima para MongoDB - conserva nombre original del CSV.
        MongoDB permite espacios, acentos y la mayoría de caracteres.
        Solo elimina caracteres que MongoDB no permite en nombres de colección.
        """
        if not name:
            return "default"
        
        # Solo eliminar/reemplazar caracteres que MongoDB NO permite
        normalized = name.replace("$", "")  # MongoDB no permite $ en nombres
        normalized = normalized.replace("\0", "")  # No permite caracteres null
        normalized = normalized.strip()  # Quitar espacios al inicio/fin
        
        # Si empieza con "system.", agregar prefijo (reservado por MongoDB)
        if normalized.lower().startswith("system."):
            normalized = "retail_" + normalized
        
        return normalized if normalized else "default"

    def process_item(self, item, spider):
        if spider.name != "simple_product_spider":
            print(f"[ProductMongo] Item ignorado | spider={spider.name}")
            return item

        # Obtener retail y producto del item
        retail = item.get("retail", "default")
        producto = item.get("producto", "default")
        
        # Normalizar nombre del retail para usar como colección
        col_name = self._normalize_name(retail)
        
        # BD fija según ambiente (colecciones por retail)
        db_name = "raw_productos_playwright" if self.is_prod else "TEST_raw_productos_playwright"
        
        # Conectar a la BD fija
        db = self.client[db_name]
        
        # Obtener colección del retail (colección = retail, no producto)
        # NOTA: La limpieza de BD se hace en el DAG antes de iniciar scraping
        col = db[col_name]

        # Crear documento (producto ahora es campo dentro del documento)
        doc = {
            "fecha_scraping": self.run_ts,
            "producto": producto,
            "marca":    item.get("marca"),
            "pais":     item.get("pais"),
            "retail":   retail,
            "url":      item.get("url"),
            "data": {"html_raw": item.get("html_raw")},
        }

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
        
        print("[VariableMongo][OPEN] NOTA: Limpieza de BD se hace en DAG, no aquí")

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