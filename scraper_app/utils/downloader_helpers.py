# utils/downloader_helpers.py
from bs4 import BeautifulSoup
import random, subprocess, os, sys, time
from urllib.parse import urlparse
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.86 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
]

def estructura_incompleta(response):
    esperado = [
        'div#main-content', 'div.render-container',
        'div.product-list', 'script[type="application/ld+json"]'
    ]
    return not all(response.css(sel) for sel in esperado)

def contenido_muy_corto(response):
    return len(response.text) < 10_000

def pagina_con_render_dinamico(response):
    texto = response.text.lower()
    patrones = ["enable javascript", "please wait",
                "verifying browser", "cloudflare",
                "press and hold", "checking your browser"]
    return any(p in texto for p in patrones)

def detectar_captcha(html, captcha_tipo="no"):
    soup = BeautifulSoup(html, "html.parser")
    is_cloudflare = bool(soup.select_one("#challenge-form, #cf-content, .cf-browser-verification"))
    is_recaptcha  = bool(soup.select_one("div.g-recaptcha, .grecaptcha-badge, div.recaptcha-checkbox"))
    if captcha_tipo == "cloudflare" and is_cloudflare: return True, "cloudflare"
    if captcha_tipo == "recaptcha"  and is_recaptcha:  return True, "recaptcha"
    if captcha_tipo == "no":
        if is_cloudflare: return True, "cloudflare"
        if is_recaptcha:  return True, "recaptcha"
    return False, "no"

def run_selenium_fallback(url, captcha_tipo, counter, project_dir, logger):
    """Lanza el runner por subprocess y devuelve (ok, html_path)"""
    python_cmd = "python" if sys.platform.startswith("win") else "python3"
    res = subprocess.run(
        [python_cmd,
         "scraper_app/spiders/selenium_tools/selenium_fallback_runner.py",
         url, captcha_tipo, str(counter), project_dir],
        text=True, capture_output=True
    )
    if res.returncode != 0:
        logger.error(f"[MW] Selenium fallback ERROR ({res.returncode}) {url}\n{res.stderr}")
        return False
    logger.info(f"[MW] Selenium fallback OK {url}")
    return True