# Scraper App

Proyecto Scrapy + Playwright para recolectar HTML renderizado de productos y variables, almacenar los resultados en MongoDB y alimentar un pipeline posterior coordinado desde Airflow.

## Resumen
- **Spiders**:
  - `simple_product_spider`: shard numérico por retailer; lee `data/input/[prod|dev]/edaSisPricingInt*.csv`.
  - `simple_variable_spider`: shard numérico por filas; lee `data/input/[prod|dev]/edaSisPricingInt_variables.csv`.
- **Pipelines**:
  - Limpieza agresiva del HTML (`CleanRawHtmlPipeline`).
  - Inserción en MongoDB con estructura por retail (`ProductMongoPipeline`) o por país (`VariableMongoPipeline`).
- **Integración**:
  - Contenedor Docker (`Dockerfile`) pensado para ser lanzado por Airflow `DockerOperator`.
  - Variables de entorno controlan el ambiente de ejecución (`IS_PROD`, `MONGO_URI`, etc.).

## Requisitos
- Python 3.10 (o contenedor oficial `python:3.10-slim`).
- Node/Playwright no es requerido en host ya que el proyecto instala los navegadores dentro del contenedor o via `playwright install`.
- Servicios remotos accesibles:
  - MongoDB (`raw_productos_playwright`, `raw_variables_playwright`, `clean_*`).
- Dependencias Python listadas en `requirements.txt` (`scrapy`, `scrapy-playwright`, `pymongo`, etc.).

## Instalación local
```bash
cd /home/caoba/TESIS/scraper/scrapy/scraper_app
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium
```

### Variables de entorno
Configura antes de ejecutar spiders (puedes usar `.env` y `python-dotenv` si lo deseas):
```bash
export IS_PROD=True                # Usa CSVs de prod y bases reales
export MONGO_URI="mongodb://host.docker.internal:27017"
export MONGO_RESTART=False         # Airflow controla la limpieza; en local normalmente False
```

### Archivos de entrada
- `data/input/prod/edaSisPricingInt.csv`: catálogo principal (usado cuando `IS_PROD=True`).
- `data/input/dev/edaSisPricingInt2.csv`: dataset reducido de desarrollo (cuando `IS_PROD=False`).
- `data/input/prod/edaSisPricingInt_variables.csv`: variables asociadas.

Los shards calculan automáticamente qué filas procesar a partir de los campos `Retail` o `Pais`.

## Ejecución de spiders
### Productos
```bash
scrapy crawl simple_product_spider \
  -a shard=0 \
  -a total_shards=1
```
- Usa Playwright (Chromium headless) con scroll progresivo y timeout de 10 minutos.
- Inserta el HTML limpio en MongoDB (`raw_productos_playwright`) con colecciones por retailer.

### Variables
```bash
scrapy crawl simple_variable_spider \
  -a shard=0 \
  -a total_shards=1
```
- Inserta los resultados en `raw_variables_playwright`, con colecciones nombradas por país.

#### Sharding
- `shard`: índice del worker (comienza en 0).
- `total_shards`: cantidad total de workers paralelos (controlado desde Airflow).
- Para depuración, usa `shard=0 -a total_shards=1` para procesar todo con un solo worker.

## Logs y monitoreo
- Archivo principal: `logs/scrapy_run.log` (se reinicia en cada ejecución).
- Los pipelines imprimen información detallada sobre inserciones, tamaños de HTML y errores.
- Manejo de errores avanzado en `errback`: se captura la excepción y se almacena un documento en Mongo con el detalle en `html_raw`.

## Contenedor Docker
```bash
docker build -t sboterop/scrapy-app:latest .
```
- Instala dependencias del sistema necesarias para Playwright.
- Ejecuta `playwright install chromium` y `install-deps`.
- Comando por defecto: `scrapy crawl simple_product_spider`.
- Airflow sobrescribe el comando para lanzar spiders específicos con sharding.

### Ejecutar contenedor manualmente
```bash
docker run --rm \
  --network airflow_net \
  -e IS_PROD=True \
  -e MONGO_URI="mongodb://host.docker.internal:27017" \
  sboterop/scrapy-app:latest \
  scrapy crawl simple_variable_spider -a shard=0 -a total_shards=2
```

## Integración con Airflow
- El DAG `airflow/dags/dag_scrapy.py` ejecuta los spiders vía `DockerOperator`.
- Variables de entorno (`IS_PROD`, `MONGO_URI`, `MONGO_RESTART`) se propagan desde Airflow.
- La base de datos se limpia antes de cada corrida con la tarea `clean_mongodb`.
- Tras el scraping, Airflow publica IDs en RabbitMQ y migra los datos limpios a PostgreSQL.

## Herramientas auxiliares
- `test_playwright_setup.py`: valida que Playwright pueda abrir un navegador y cargar una página.
  ```bash
  python test_playwright_setup.py
  ```
- `PLAYWRIGHT_README.md`: notas adicionales para solucionar problemas con Playwright.

## Buenas prácticas
- Mantener la imagen Docker actualizada antes de lanzar el DAG (`docker push sboterop/scrapy-app:latest`).
- Usar `MONGO_RESTART=False` en ejecuciones locales para evitar perder datos accidentalmente.
- Revisar `scraper_app/pipelines.py` si necesitas ajustar la limpieza de HTML o la forma de guardar documentos.
- Validar los CSV de entrada antes de ejecutar (columnas obligatorias: `URL`, `Retail`, `Pais`, `Producto`, `Nombre marca`).


