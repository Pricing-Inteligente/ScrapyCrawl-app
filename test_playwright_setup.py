#!/usr/bin/env python3
"""
Script de prueba para verificar que Playwright está correctamente instalado.

Ejecutar con: python test_playwright_setup.py
"""

import sys

def test_imports():
    """Verifica que todos los imports necesarios funcionen."""
    print("🔍 Verificando imports...")
    
    try:
        import scrapy
        print("  ✅ scrapy")
    except ImportError as e:
        print(f"  ❌ scrapy: {e}")
        return False
    
    try:
        import playwright
        print("  ✅ playwright")
    except ImportError as e:
        print(f"  ❌ playwright: {e}")
        return False
    
    try:
        from scrapy_playwright.handler import ScrapyPlaywrightDownloadHandler
        print("  ✅ scrapy_playwright")
    except ImportError as e:
        print(f"  ❌ scrapy_playwright: {e}")
        return False
    
    try:
        from scrapy_playwright.page import PageMethod
        print("  ✅ scrapy_playwright.page")
    except ImportError as e:
        print(f"  ❌ scrapy_playwright.page: {e}")
        return False
    
    return True


def test_playwright_browser():
    """Verifica que Playwright pueda iniciar un navegador."""
    print("\n🌐 Verificando instalación de navegadores Playwright...")
    
    try:
        from playwright.sync_api import sync_playwright
        
        with sync_playwright() as p:
            # Intenta listar los navegadores disponibles
            print("  ✅ Playwright API disponible")
            
            # Intenta lanzar Chromium
            try:
                browser = p.chromium.launch(headless=True)
                print("  ✅ Chromium instalado y funcional")
                browser.close()
                return True
            except Exception as e:
                print(f"  ❌ Error al lanzar Chromium: {e}")
                print("  ℹ️  Ejecuta: playwright install chromium")
                return False
                
    except Exception as e:
        print(f"  ❌ Error al verificar Playwright: {e}")
        return False


def test_scrapy_settings():
    """Verifica que las configuraciones de Scrapy estén correctas."""
    print("\n⚙️  Verificando configuración de Scrapy...")
    
    try:
        from scraper_app import settings
        
        # Verificar DOWNLOAD_HANDLERS
        if hasattr(settings, 'DOWNLOAD_HANDLERS'):
            handlers = settings.DOWNLOAD_HANDLERS
            if 'scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler' in handlers.values():
                print("  ✅ DOWNLOAD_HANDLERS configurado correctamente")
            else:
                print("  ⚠️  DOWNLOAD_HANDLERS no contiene ScrapyPlaywrightDownloadHandler")
        else:
            print("  ⚠️  DOWNLOAD_HANDLERS no está definido")
        
        # Verificar PLAYWRIGHT_BROWSER_TYPE
        if hasattr(settings, 'PLAYWRIGHT_BROWSER_TYPE'):
            print(f"  ✅ PLAYWRIGHT_BROWSER_TYPE = {settings.PLAYWRIGHT_BROWSER_TYPE}")
        else:
            print("  ⚠️  PLAYWRIGHT_BROWSER_TYPE no está definido")
        
        # Verificar PLAYWRIGHT_LAUNCH_OPTIONS
        if hasattr(settings, 'PLAYWRIGHT_LAUNCH_OPTIONS'):
            options = settings.PLAYWRIGHT_LAUNCH_OPTIONS
            print(f"  ✅ PLAYWRIGHT_LAUNCH_OPTIONS configurado")
            print(f"     - headless: {options.get('headless', 'not set')}")
            print(f"     - args: {len(options.get('args', []))} argumentos")
        else:
            print("  ⚠️  PLAYWRIGHT_LAUNCH_OPTIONS no está definido")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Error al cargar settings: {e}")
        return False


def main():
    """Ejecuta todas las pruebas."""
    print("="*60)
    print("🧪 TEST DE CONFIGURACIÓN DE PLAYWRIGHT")
    print("="*60)
    
    results = []
    
    # Test 1: Imports
    results.append(test_imports())
    
    # Test 2: Playwright Browser
    results.append(test_playwright_browser())
    
    # Test 3: Scrapy Settings
    results.append(test_scrapy_settings())
    
    # Resumen
    print("\n" + "="*60)
    print("📊 RESUMEN")
    print("="*60)
    
    if all(results):
        print("✅ Todos los tests pasaron correctamente!")
        print("\n🚀 Puedes ejecutar el spider con:")
        print("   scrapy crawl simple_product_spider")
        return 0
    else:
        print("❌ Algunos tests fallaron.")
        print("\n🔧 Soluciones sugeridas:")
        print("   1. Instalar dependencias: pip install -r requirements.txt")
        print("   2. Instalar Playwright: playwright install chromium")
        print("   3. Instalar deps de sistema: playwright install-deps")
        return 1


if __name__ == "__main__":
    sys.exit(main())

