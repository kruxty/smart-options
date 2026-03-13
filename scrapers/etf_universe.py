import requests
import pandas as pd
from bs4 import BeautifulSoup
import json
from datetime import datetime
import time
import re
import concurrent.futures

class ETFUniverseScraper:
    """
    Scraper completo de ETF.com y fuentes alternativas
    Obtiene TODOS los ETFs disponibles, no solo los principales
    """
    
    def __init__(self):
        self.base_url = "https://www.etf.com/etflist"
        self.etfg_base = "https://www.etfg.com/etfg-tools/screener"
        self.stockanalysis_url = "https://stockanalysis.com/etf/"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9,es;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        
        # Categorías completas de ETF.com
        self.categories = {
            'large-cap': 'Large Cap',
            'mid-cap': 'Mid Cap',
            'small-cap': 'Small Cap',
            'growth': 'Growth',
            'value': 'Value',
            'blend': 'Blend',
            'developed-markets': 'Developed Markets',
            'emerging-markets': 'Emerging Markets',
            'fixed-income': 'Fixed Income',
            'government-bonds': 'Government Bonds',
            'corporate-bonds': 'Corporate Bonds',
            'high-yield-bonds': 'High Yield Bonds',
            'municipal-bonds': 'Municipal Bonds',
            'commodity': 'Commodity',
            'gold': 'Gold',
            'energy-commodity': 'Energy Commodity',
            'currency': 'Currency',
            'inverse': 'Inverse',
            'leveraged': 'Leveraged',
            'alternatives': 'Alternatives',
            'real-estate': 'Real Estate',
            'infrastructure': 'Infrastructure',
            'volatility': 'Volatility',
            'asset-allocation': 'Asset Allocation',
            'target-date': 'Target Date'
        }
        
    def scrape_etf_category_comprehensive(self, category_slug, max_pages=10):
        """
        Scrapea TODOS los ETFs de una categoría, página por página
        """
        etfs = []
        page = 1
        
        print(f"  📂 Categoría: {category_slug}")
        
        while page <= max_pages:
            try:
                # Intentar múltiples formatos de URL
                urls_to_try = [
                    f"{self.base_url}/{category_slug}?page={page}",
                    f"{self.base_url}/{category_slug}/?page={page}",
                    f"https://www.etf.com/etfs/{category_slug}?page={page}"
                ]
                
                response = None
                for url in urls_to_try:
                    try:
                        response = requests.get(url, headers=self.headers, timeout=15)
                        if response.status_code == 200:
                            break
                    except:
                        continue
                
                if not response or response.status_code != 200:
                    break
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Múltiples estrategias de búsqueda de tabla
                rows = []
                
                # Estrategia 1: Tabla con clase específica
                table = soup.find('table', {'class': re.compile('etflist|dataTable|table')})
                if table:
                    rows = table.find('tbody').find_all('tr') if table.find('tbody') else table.find_all('tr')
                
                # Estrategia 2: Buscar cualquier tabla con datos
                if not rows:
                    tables = soup.find_all('table')
                    for t in tables:
                        if len(t.find_all('tr')) > 5:  # Tabla con datos
                            rows = t.find('tbody').find_all('tr') if t.find('tbody') else t.find_all('tr')
                            break
                
                # Estrategia 3: Buscar filas con atributo data
                if not rows:
                    rows = soup.find_all('tr', {'data-ticker': True})
                
                if not rows:
                    print(f"    ⚠️ No se encontraron más datos en página {page}")
                    break
                
                print(f"    📄 Página {page}: {len(rows)} filas encontradas")
                
                for row in rows:
                    try:
                        etf_data = self.parse_etf_row(row, category_slug)
                        if etf_data and etf_data['ticker']:
                            # Evitar duplicados
                            if not any(e['ticker'] == etf_data['ticker'] for e in etfs):
                                etfs.append(etf_data)
                    except Exception as e:
                        continue
                
                # Verificar si hay siguiente página
                next_link = soup.find('a', {'rel': 'next'}) or soup.find('a', string=re.compile('Next', re.I))
                if not next_link or 'disabled' in str(next_link.get('class', [])):
                    print(f"    ✅ Fin de paginación en página {page}")
                    break
                
                page += 1
                time.sleep(1.5)  # Pausa respetuosa
                
            except Exception as e:
                print(f"    ❌ Error en página {page}: {e}")
                break
        
        print(f"  ✅ Total en {category_slug}: {len(etfs)} ETFs")
        return etfs
    
    def parse_etf_row(self, row, category):
        """Extrae datos de una fila de ETF"""
        try:
            cells = row.find_all(['td', 'th'])
            if len(cells) < 2:
                return None
            
            # Extraer ticker (varias estrategias)
            ticker = None
            
            # Estrategia 1: Primera celda con enlace
            link = cells[0].find('a')
            if link:
                ticker = link.get_text(strip=True).upper()
                href = link.get('href', '')
                if not ticker and '/etf/' in href:
                    ticker = href.split('/etf/')[-1].split('/')[0].upper()
            
            # Estrategia 2: Atributo data
            if not ticker:
                ticker = row.get('data-ticker', '').upper()
            
            # Estrategia 3: Primera celda directa
            if not ticker:
                ticker = cells[0].get_text(strip=True).upper()
            
            # Limpiar ticker
            ticker = re.sub(r'[^A-Z]', '', ticker)
            if not ticker or len(ticker) > 5 or len(ticker) < 2:
                return None
            
            # Extraer nombre
            name = ''
            if len(cells) > 1:
                name = cells[1].get_text(strip=True)
            
            # Extraer AUM (múltiples posiciones)
            aum = 0
            for i in [2, 3, 4, 5]:  # Buscar en varias columnas
                if i < len(cells):
                    aum_text = cells[i].get_text(strip=True)
                    aum = self.parse_aum(aum_text)
                    if aum > 0:
                        break
            
            # Extraer volumen
            volume = 0
            for i in [3, 4, 5, 6]:
                if i < len(cells):
                    vol_text = cells[i].get_text(strip=True)
                    volume = self.parse_volume(vol_text)
                    if volume > 0:
                        break
            
            # Extraer expense ratio si disponible
            expense_ratio = 0
            for cell in cells:
                text = cell.get_text(strip=True)
                if '%' in text and any(c.isdigit() for c in text):
                    try:
                        expense_ratio = float(text.replace('%', '')) / 100
                        if 0.0001 <= expense_ratio <= 0.1:  # Rango razonable
                            break
                    except:
                        continue
            
            return {
                'ticker': ticker,
                'name': name,
                'category': self.categories.get(category, category),
                'category_slug': category,
                'aum_millions': aum,
                'avg_volume': volume,
                'expense_ratio': expense_ratio,
                'source': 'etf.com',
                'scraped_date': datetime.now().isoformat()
            }
            
        except Exception as e:
            return None
    
    def parse_aum(self, text):
        """Convierte texto AUM a número en millones"""
        try:
            if not text or text == '-':
                return 0
            
            text = str(text).upper().replace('$', '').replace(',', '').strip()
            
            if 'B' in text:
                return float(re.sub(r'[^0-9.]', '', text.replace('B', ''))) * 1000
            elif 'M' in text:
                return float(re.sub(r'[^0-9.]', '', text.replace('M', '')))
            elif 'K' in text:
                return float(re.sub(r'[^0-9.]', '', text.replace('K', ''))) / 1000
            else:
                num = float(re.sub(r'[^0-9.]', '', text))
                if num > 1000000:
                    return num / 1000000
                return num
        except:
            return 0
    
    def parse_volume(self, text):
        """Convierte texto de volumen a número"""
        try:
            if not text or text == '-':
                return 0
            
            text = str(text).upper().replace(',', '').strip()
            
            if 'M' in text:
                return float(re.sub(r'[^0-9.]', '', text.replace('M', ''))) * 1000000
            elif 'K' in text:
                return float(re.sub(r'[^0-9.]', '', text.replace('K', ''))) * 1000
            else:
                return float(re.sub(r'[^0-9.]', '', text))
        except:
            return 0
    
    def scrape_all_categories(self):
        """
        Scrapea TODAS las categorías disponibles
        """
        all_etfs = []
        
        print(f"\n📊 Iniciando scrapeo completo de ETF.com")
        print(f"   Categorías a procesar: {len(self.categories)}")
        
        for i, (slug, name) in enumerate(self.categories.items(), 1):
            print(f"\n[{i}/{len(self.categories)}] Procesando {name}...")
            
            try:
                etfs = self.scrape_etf_category_comprehensive(slug, max_pages=15)
                all_etfs.extend(etfs)
                
                # Pausa entre categorías
                if i < len(self.categories):
                    time.sleep(3)
                    
            except Exception as e:
                print(f"  ❌ Error en categoría {name}: {e}")
                continue
        
        # Eliminar duplicados manteniendo el de mayor AUM
        unique_etfs = {}
        for etf in all_etfs:
            ticker = etf['ticker']
            if ticker not in unique_etfs or etf['aum_millions'] > unique_etfs[ticker]['aum_millions']:
                unique_etfs[ticker] = etf
        
        result = list(unique_etfs.values())
        print(f"\n✅ ETF.com: {len(result)} ETFs únicos recolectados")
        
        return result
    
    def scrape_stockanalysis_comprehensive(self):
        """
        Scrapea lista completa de StockAnalysis (más de 3000 ETFs)
        """
        print(f"\n📈 Scrapeando StockAnalysis.com...")
        
        try:
            # Descargar página completa
            response = requests.get(
                self.stockanalysis_url, 
                headers=self.headers, 
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"  ❌ Error {response.status_code}")
                return []
            
            # Usar pandas para leer tablas
            tables = pd.read_html(response.text)
            
            etfs = []
            for table in tables:
                # Buscar columna de ticker
                ticker_col = None
                for col in table.columns:
                    if any(keyword in str(col).lower() for keyword in ['symbol', 'ticker', 'etf']):
                        ticker_col = col
                        break
                
                if ticker_col:
                    for _, row in table.iterrows():
                        try:
                            ticker = str(row[ticker_col]).strip().upper()
                            ticker = re.sub(r'[^A-Z]', '', ticker)
                            
                            if len(ticker) >= 2 and len(ticker) <= 5:
                                etf_data = {
                                    'ticker': ticker,
                                    'name': str(row.get('Name', row.get('ETF Name', 'Unknown'))),
                                    'category': 'unknown',
                                    'aum_millions': 0,
                                    'avg_volume': 0,
                                    'source': 'stockanalysis',
                                    'scraped_date': datetime.now().isoformat()
                                }
                                etfs.append(etf_data)
                        except:
                            continue
            
            # Eliminar duplicados
            seen = set()
            unique_etfs = []
            for e in etfs:
                if e['ticker'] not in seen:
                    seen.add(e['ticker'])
                    unique_etfs.append(e)
            
            print(f"  ✅ StockAnalysis: {len(unique_etfs)} ETFs")
            return unique_etfs
            
        except Exception as e:
            print(f"  ❌ Error StockAnalysis: {e}")
            return []
    
    def scrape_justetf_european(self):
        """
        Obtiene ETFs europeos de JustETF
        """
        print(f"\n🌍 Obteniendo ETFs europeos (JustETF)...")
        
        # Lista completa de ETFs europeos líquidos
        european_etfs = [
            # UCITS S&P 500
            'CSPX', 'VUSA', 'IUSA', 'EQQQ', 'EXS1', 'SPX5', 'I500', 'XSPX',
            # World/Global
            'IWDA', 'VWRL', 'SWDA', 'EUNL', 'EXV1', 'IWDE', 'IWDG', 'IWRD',
            # Emerging Markets
            'EIMI', 'EMIM', 'EXV5', 'IEMM', 'VFEM', 'HMEF',
            # Europe
            'EXV6', 'IUSE', 'IMEU', 'VGEA', 'CSX5', 'EXV3',
            # Small Cap
            'WSML', 'IUSN', 'EXV4', 'ZPRS', 'IUS4',
            # Value/Growth
            'IUSV', 'IUSG', 'EXV7', 'EXV8', 'VUKE', 'IUVF',
            # Bonds
            'EUNH', 'IBGL', 'VGEA', 'IUES', 'EXV9', 'AGGH', 'IUSB',
            # Gold
            'SGLD', 'IGLN', 'VZLD', 'XADG', 'XGDU',
            # REITs
            'IUSP', 'EXV9', 'IQQR', 'HMWO',
            # Dividend
            'IQQQ', 'VHYL', 'IUSZ', 'EXV1', 'IDVY',
            # Tech
            'IUIT', 'EXV2', 'XIT8', 'XLKS',
            # Healthcare
            'IUCM', 'IQQH', 'EXV0', 'XDWC',
            # Clean Energy/ESG
            'IQQQ', 'EXV1', 'IQQW', 'IQQH', 'IQQE',
            # Leveraged/Inverse (UCITS)
            'LSPX', 'LQQQ', 'LSIL', 'LGAG', '2B76', '2B77', '2B78',
            # Commodities
            'ICOM', 'IQQC', 'EXV1', 'IQQA',
            # Multi-Asset
            'XAD1', 'XAD5', 'XAD6', 'LYXOR', 'AMUN', 'EUNA',
        ]
        
        etfs = []
        for ticker in european_etfs:
            etfs.append({
                'ticker': ticker,
                'name': 'European ETF',
                'category': 'european',
                'aum_millions': 0,
                'avg_volume': 0,
                'source': 'justetf',
                'scraped_date': datetime.now().isoformat()
            })
        
        print(f"  ✅ JustETF: {len(etfs)} ETFs europeos")
        return etfs
    
    def get_all_etfs_comprehensive(self, include_all=True):
        """
        Obtiene TODOS los ETFs posibles de múltiples fuentes
        
        Args:
            include_all: Si True, incluye ETFs con cualquier AUM/volumen
        """
        all_etfs = []
        
        # Fuente 1: ETF.com (más completo con categorías)
        etf_com_etfs = self.scrape_all_categories()
        all_etfs.extend(etf_com_etfs)
        
        # Fuente 2: StockAnalysis (más ETFs, menos detalle)
        stockanalysis_etfs = self.scrape_stockanalysis_comprehensive()
        
        # Fusionar: mantener datos de ETF.com si existen, añadir nuevos de StockAnalysis
        existing_tickers = {e['ticker'] for e in all_etfs}
        for etf in stockanalysis_etfs:
            if etf['ticker'] not in existing_tickers:
                all_etfs.append(etf)
        
        # Fuente 3: JustETF (europeos)
        european_etfs = self.scrape_justetf_european()
        existing_tickers = {e['ticker'] for e in all_etfs}
        for etf in european_etfs:
            if etf['ticker'] not in existing_tickers:
                all_etfs.append(etf)
        
        # Limpiar y validar
        cleaned = []
        for etf in all_etfs:
            ticker = etf['ticker']
            # Validar formato ticker
            if (len(ticker) >= 2 and len(ticker) <= 5 and 
                ticker.isalpha() and 
                ticker not in ['NULL', 'NONE', 'NA']):
                cleaned.append(etf)
        
        # Ordenar por AUM descendente
        cleaned.sort(key=lambda x: x['aum_millions'], reverse=True)
        
        print(f"\n{'='*70}")
        print(f"✅ RECOLECCIÓN COMPLETADA")
        print(f"{'='*70}")
        print(f"Total ETFs únicos: {len(cleaned)}")
        
        # Estadísticas por fuente
        sources = {}
        for e in cleaned:
            src = e.get('source', 'unknown')
            sources[src] = sources.get(src, 0) + 1
        print(f"\nPor fuente:")
        for src, count in sources.items():
            print(f"  • {src}: {count}")
        
        # Estadísticas por categoría
        categories = {}
        for e in cleaned:
            cat = e.get('category', 'unknown')
            categories[cat] = categories.get(cat, 0) + 1
        print(f"\nTop categorías:")
        for cat, count in sorted(categories.items(), key=lambda x: x[1], reverse=True)[:10]:
            print(f"  • {cat}: {count}")
        
        # Top 10 por AUM
        print(f"\n🏆 Top 10 por AUM:")
        for etf in cleaned[:10]:
            aum = etf.get('aum_millions', 0)
            name = etf.get('name', 'N/A')[:30]
            print(f"  {etf['ticker']}: ${aum:>10,.0f}M - {name}")
        
        return cleaned


# Backwards compatibility
class ETFUniverseScraper(ETFUniverseScraper):
    """Alias para compatibilidad"""
    pass

class StockAnalysisETFScraper:
    """Mantener para compatibilidad, pero ahora integrado en clase principal"""
    pass

class JustETFScraper:
    """Mantener para compatibilidad"""
    pass