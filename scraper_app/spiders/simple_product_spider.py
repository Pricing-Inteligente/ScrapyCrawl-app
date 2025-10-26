import scrapy
import pandas as pd
import os
import sys
import subprocess
import random
from ..settings import BASE_DIR, IS_PROD


class SimpleProductSpider(scrapy.Spider):
    name = "simple_product_spider"

    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.86 Safari/537.36",
        "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
    ]

    def __init__(self, shard=0, total_shards=1, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.shard = int(shard)
        self.total_shards = int(total_shards)
        self.counter = 1

    def start_requests(self):
        csv_path = os.path.join(
            BASE_DIR, "data", "input",
            "prod" if IS_PROD else "dev",
            "edaSisPricingInt.csv" if IS_PROD else "edaSisPricingInt2.csv"
        )
        df = pd.read_csv(csv_path)
        total_urls = len(df)
        self.logger.info(f"[SimpleProductSpider] Total URLs={total_urls} | Shard {self.shard}/{self.total_shards}")

        for idx, row in df.iterrows():
            if idx % self.total_shards != self.shard:
                continue
            
            # Create a dummy request that will be processed by selenium_process
            yield scrapy.Request(
                url=row["URL"],
                callback=self.selenium_process,
                meta={
                    "pais": row.get("Pais"),
                    "retail": row.get("Retail"),
                    "producto": row.get("Producto"),
                    "marca": row.get("Nombre marca"),
                    "captcha_tipo": row.get("Captcha", "no")
                },
                dont_filter=True
            )

    def selenium_process(self, response):
        """Process URL using SeleniumBase via subprocess (like page_downloader.py)"""
        url = response.url
        meta = response.meta
        
        self.logger.info(f"[SimpleProductSpider] Processing with Selenium: {url}")
        
        try:
            # Use subprocess to call selenium_fallback_runner.py (like page_downloader.py does)
            html_content = self._process_with_selenium_subprocess(url, meta)
            
            if html_content:
                # Yield the actual HTML content to the pipeline (like original simple_product_spider)
                yield {
                    "url": url,
                    "html_raw": html_content,  # Real HTML content from Selenium
                    "pais": meta["pais"],
                    "retail": meta["retail"],
                    "producto": meta["producto"],
                    "marca": meta["marca"]
                }
            else:
                self.logger.warning(f"[SimpleProductSpider] Failed to get HTML content for: {url}")
                
        except Exception as e:
            self.logger.error(f"[SimpleProductSpider] Error processing {url}: {e}")

    def _process_with_selenium_subprocess(self, url, meta):
        """Call selenium_fallback_runner.py via subprocess and return HTML content"""
        try:
            if sys.platform.startswith("win"):
                python_cmd = "python"
            else:
                python_cmd = "python3"

            # Get the project directory (same as page_downloader.py)
            project_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

            res = subprocess.run([
                python_cmd, 
                "scraper_app/scraper_app/spiders/selenium_tools/selenium_fallback_runner.py",
                url,
                meta.get("captcha_tipo", "no"),
                str(self.counter),
                project_dir
            ], text=True, capture_output=True)
            
            if res.returncode != 0:
                self.logger.error(f"Selenium subprocess failed ({res.returncode}) for {url}\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}")
                return None
            else:
                self.logger.info(f"Selenium subprocess OK for {url}")
                
                # Extract HTML content from stdout
                html_content = self._extract_html_from_stdout(res.stdout)
                if html_content:
                    self.logger.info(f"HTML content extracted: {len(html_content):,} chars")
                    self.counter += 1
                    return html_content
                else:
                    self.logger.warning(f"No HTML content found in stdout for {url}")
                    return None
                
        except Exception as e:
            self.logger.error(f"Error calling selenium subprocess for {url}: {e}")
            return None

    def _extract_html_from_stdout(self, stdout):
        """Extract HTML content from selenium_fallback_runner.py stdout"""
        try:
            # Look for the HTML markers in stdout
            start_marker = "SELENIUM_HTML_START"
            end_marker = "SELENIUM_HTML_END"
            
            start_idx = stdout.find(start_marker)
            end_idx = stdout.find(end_marker)
            
            if start_idx != -1 and end_idx != -1:
                # Extract HTML content between markers
                html_start = start_idx + len(start_marker)
                html_content = stdout[html_start:end_idx].strip()
                return html_content
            else:
                self.logger.warning("HTML markers not found in stdout")
                return None
                
        except Exception as e:
            self.logger.error(f"Error extracting HTML from stdout: {e}")
            return None