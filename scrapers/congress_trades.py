import requests
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime, timedelta
import time
import re

class CongressScraper:
    def __init__(self, db):
        self.db = db
        self.base_url = "https://www.capitoltrades.com"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
    
    def scrape_recent_trades(self, days_back=30):
        """Scrapea trades recientes de congresistas"""
        trades = []
        page = 1
        
        while True:
            try:
                url = f"{self.base_url}/trades?page={page}"
                response = requests.get(url, headers=self.headers, timeout=30)
                
                if response.status_code != 200:
                    break
                
                soup = BeautifulSoup(response.content, 'html.parser')
                
                # Buscar tabla de trades
                rows = soup.find_all('tr', class_=re.compile('trade-row|q-tr'))
                
                if not rows:
                    break
                
                for row in rows:
                    try:
                        cells = row.find_all('td')
                        if len(cells) < 6:
                            continue
                        
                        # Extraer datos
                        politician = cells[0].get_text(strip=True)
                        ticker = cells[1].get_text(strip=True)
                        asset_type = cells[2].get_text(strip=True)
                        tx_type = cells[3].get_text(strip=True)  # Buy/Sell
                        amount = cells[4].get_text(strip=True)
                        date_str = cells[5].get_text(strip=True)
                        
                        # Parsear monto
                        amount_clean = re.findall(r'\$[\d,]+', amount)
                        amount_min = 0
                        amount_max = 0
                        if amount_clean:
                            amounts = [int(a.replace('$', '').replace(',', '')) 
                                     for a in amount_clean]
                            amount_min = min(amounts) if amounts else 0
                            amount_max = max(amounts) if amounts else 0
                        
                        # Parsear fecha
                        try:
                            trade_date = datetime.strptime(date_str, '%Y-%m-%d')
                        except:
                            trade_date = datetime.now()
                        
                        # Solo trades recientes
                        if trade_date < datetime.now() - timedelta(days=days_back):
                            continue
                        
                        trade_data = {
                            'politician': politician,
                            'ticker': ticker,
                            'type': tx_type.upper(),
                            'asset_type': asset_type,
                            'amount_min': amount_min,
                            'amount_max': amount_max,
                            'date': trade_date.strftime('%Y-%m-%d'),
                            'description': f"{politician} {tx_type} {ticker}"
                        }
                        
                        trades.append(trade_data)
                        self.db.save_congress_trade(trade_data)
                        
                    except Exception as e:
                        continue
                
                print(f"📄 Página {page}: {len(rows)} trades encontrados")
                page += 1
                time.sleep(2)
                
                # Limitar páginas para no saturar
                if page > 10:
                    break
                    
            except Exception as e:
                print(f"Error en página {page}: {e}")
                break
        
        return pd.DataFrame(trades)
    
    def get_politician_performance(self, politician_name):
        """Obtiene rendimiento histórico de un político específico"""
        # Datos de ejemplo - en producción scrapearía perfil individual
        # Nancy Pelosi: ~16,930% retorno histórico
        performance_data = {
            'Nancy Pelosi': {'return': 16930, 'win_rate': 0.65},
            'Josh Gottheimer': {'return': 8900, 'win_rate': 0.58},
            'Dan Crenshaw': {'return': 3200, 'win_rate': 0.52}
        }
        return performance_data.get(politician_name, {'return': 0, 'win_rate': 0.5})