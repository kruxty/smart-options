import json
import os
from datetime import datetime, timedelta
from typing import List, Dict
import pandas as pd

# Importar scrapers
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scrapers.etf_universe import ETFUniverseScraper, StockAnalysisETFScraper, JustETFScraper
from config.tickers import get_sp500_tickers

class TickerManager:
    """
    Gestiona el universo completo de tickers:
    - S&P 500 (actualizado semanalmente)
    - ETFs (actualizado diariamente desde ETF.com)
    - Persistencia en JSON con metadatos
    """
    
    def __init__(self, data_dir='data'):
        self.data_dir = data_dir
        self.universe_file = os.path.join(data_dir, 'universe.json')
        self.ensure_data_dir()
        
    def ensure_data_dir(self):
        """Crea directorio de datos si no existe"""
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
    
    def load_universe(self) -> Dict:
        """
        Carga universo desde fichero JSON
        Retorna estructura con metadatos
        """
        if not os.path.exists(self.universe_file):
            return self.create_empty_universe()
        
        try:
            with open(self.universe_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error cargando universo: {e}")
            return self.create_empty_universe()
    
    def create_empty_universe(self) -> Dict:
        """Crea estructura base vacía"""
        return {
            'metadata': {
                'created_at': datetime.now().isoformat(),
                'version': '1.0',
                'total_tickers': 0
            },
            'sp500': {
                'tickers': [],
                'last_updated': None,
                'source': 'wikipedia'
            },
            'etfs': {
                'tickers': [],
                'details': {},  # Info adicional por ticker
                'last_updated': None,
                'source': 'etf.com'
            },
            'combined': []  # Lista plana única
        }
    
    def save_universe(self, universe: Dict):
        """Guarda universo a JSON"""
        universe['metadata']['updated_at'] = datetime.now().isoformat()
        universe['metadata']['total_tickers'] = len(universe.get('combined', []))
        
        with open(self.universe_file, 'w') as f:
            json.dump(universe, f, indent=2)
        
        print(f"💾 Universo guardado: {universe['metadata']['total_tickers']} tickers")
    
    def needs_update(self, component: str, max_age_hours: int = 24) -> bool:
        """
        Verifica si un componente necesita actualización
        """
        universe = self.load_universe()
        
        if component == 'sp500':
            last = universe['sp500'].get('last_updated')
            max_age = 168  # 7 días para S&P 500
        else:  # etfs
            last = universe['etfs'].get('last_updated')
            max_age = max_age_hours  # 24 horas para ETFs
        
        if not last:
            return True
        
        last_dt = datetime.fromisoformat(last)
        age = datetime.now() - last_dt
        
        return age > timedelta(hours=max_age)
    
    def update_sp500(self, force=False) -> List[str]:
        """
        Actualiza lista S&P 500 desde Wikipedia
        """
        if not force and not self.needs_update('sp500'):
            print("✅ S&P 500 está actualizado")
            universe = self.load_universe()
            return universe['sp500']['tickers']
        
        print("🔄 Actualizando S&P 500...")
        tickers = get_sp500_tickers()
        
        universe = self.load_universe()
        universe['sp500'] = {
            'tickers': tickers,
            'last_updated': datetime.now().isoformat(),
            'count': len(tickers),
            'source': 'wikipedia'
        }
        
        self.save_universe(universe)
        print(f"✅ S&P 500: {len(tickers)} tickers")
        return tickers
    
    def update_etfs(self, force=False, min_aum=50, min_volume=100000) -> List[str]:
        """
        Actualiza lista ETFs desde ETF.com y fuentes alternativas
        """
        if not force and not self.needs_update('etfs'):
            print("✅ ETFs están actualizados")
            universe = self.load_universe()
            return universe['etfs']['tickers']
        
        print("🔄 Actualizando ETFs...")
        
        all_etfs = []
        etf_details = {}
        
        # Fuente 1: ETF.com (primaria)
        try:
            scraper = ETFUniverseScraper()
            etfs = scraper.get_all_etfs(min_aum=min_aum, min_volume=min_volume)
            for etf in etfs:
                all_etfs.append(etf['ticker'])
                etf_details[etf['ticker']] = etf
            print(f"  📊 ETF.com: {len(etfs)} ETFs")
        except Exception as e:
            print(f"  ⚠️ ETF.com falló: {e}")
        
        # Fuente 2: StockAnalysis (backup)
        if len(all_etfs) < 100:
            try:
                scraper = StockAnalysisETFScraper()
                etfs = scraper.get_all_etfs()
                for ticker in etfs:
                    if ticker not in all_etfs:
                        all_etfs.append(ticker)
                        etf_details[ticker] = {
                            'ticker': ticker,
                            'category': 'unknown',
                            'source': 'stockanalysis'
                        }
                print(f"  📈 StockAnalysis: {len(etfs)} ETFs")
            except Exception as e:
                print(f"  ⚠️ StockAnalysis falló: {e}")
        
        # Fuente 3: JustETF (europeos)
        try:
            scraper = JustETFScraper()
            etfs = scraper.get_etfs()
            for ticker in etfs:
                if ticker not in all_etfs:
                    all_etfs.append(ticker)
                    etf_details[ticker] = {
                        'ticker': ticker,
                        'category': 'european',
                        'source': 'justetf'
                    }
            print(f"  🌍 JustETF: {len(etfs)} ETFs europeos")
        except Exception as e:
            print(f"  ⚠️ JustETF falló: {e}")
        
        # Limpiar y validar
        all_etfs = list(set(t.upper() for t in all_etfs if len(t) <= 5))
        all_etfs.sort()
        
        universe = self.load_universe()
        universe['etfs'] = {
            'tickers': all_etfs,
            'details': etf_details,
            'last_updated': datetime.now().isoformat(),
            'count': len(all_etfs),
            'sources': ['etf.com', 'stockanalysis', 'justetf']
        }
        
        self.save_universe(universe)
        print(f"✅ ETFs: {len(all_etfs)} tickers únicos")
        return all_etfs
    
    def build_combined_universe(self, exclude_etf_overlap=True) -> List[str]:
        """
        Construye lista única combinando S&P 500 + ETFs
        Opcionalmente excluye ETFs que son solo S&P 500 replicas
        """
        universe = self.load_universe()
        
        sp500 = set(universe['sp500'].get('tickers', []))
        etfs = set(universe['etfs'].get('tickers', []))
        
        # Identificar ETFs que son puramente S&P 500 (SPY, IVV, VOO, etc.)
        sp500_etfs = {'SPY', 'IVV', 'VOO', 'SPXL', 'SPXS', 'SPXU', 'SSO', 'UPRO', 'SH', 'SDS'}
        
        if exclude_etf_overlap:
            # Mantener SPY/IVV/VOO pero excluir otros S&P 500 replicas si queremos diversidad
            etfs_to_exclude = set()
            for etf in etfs:
                details = universe['etfs'].get('details', {}).get(etf, {})
                name = details.get('name', '').lower()
                if 's&p 500' in name or 'sp500' in name or 'spdr' in name:
                    if etf not in {'SPY', 'IVV', 'VOO'}:  # Mantener los 3 principales
                        etfs_to_exclude.add(etf)
            
            etfs = etfs - etfs_to_exclude
            print(f"  🔄 Excluidos {len(etfs_to_exclude)} ETFs S&P 500 duplicados")
        
        combined = sorted(list(sp500 | etfs))
        
        universe['combined'] = combined
        universe['metadata']['sp500_count'] = len(sp500)
        universe['metadata']['etf_count'] = len(etfs)
        universe['metadata']['overlap'] = len(sp500 & etfs)
        
        self.save_universe(universe)
        
        print(f"\n🎯 Universo combinado: {len(combined)} tickers")
        print(f"   • S&P 500: {len(sp500)}")
        print(f"   • ETFs únicos: {len(etfs)}")
        print(f"   • Solapamiento: {len(sp500 & etfs)}")
        
        return combined
    
    def get_universe_for_trading(self, max_tickers=300, priority='liquidity') -> List[str]:
        """
        Retorna lista priorizada para trading
        """
        universe = self.load_universe()
        combined = universe.get('combined', [])
        
        if len(combined) <= max_tickers:
            return combined
        
        # Priorizar por liquidez (usar datos de ETFs si disponibles)
        if priority == 'liquidity':
            etf_details = universe.get('etfs', {}).get('details', {})
            
            # Scores de liquidez
            scored = []
            for ticker in combined:
                score = 0
                if ticker in etf_details:
                    etf = etf_details[ticker]
                    score += etf.get('aum_millions', 0) / 1000  # AUM en miles de millones
                    score += etf.get('avg_volume', 0) / 1000000  # Volumen en millones
                else:
                    # S&P 500 stocks asumimos alta liquidez
                    score = 50
                
                scored.append((ticker, score))
            
            scored.sort(key=lambda x: x[1], reverse=True)
            return [t[0] for t in scored[:max_tickers]]
        
        return combined[:max_tickers]
    
    def get_ticker_info(self, ticker: str) -> Dict:
        """Retorna información disponible de un ticker"""
        universe = self.load_universe()
        
        info = {
            'ticker': ticker,
            'in_sp500': ticker in universe['sp500'].get('tickers', []),
            'is_etf': ticker in universe['etfs'].get('tickers', []),
        }
        
        if info['is_etf']:
            details = universe['etfs'].get('details', {}).get(ticker, {})
            info.update({
                'name': details.get('name', 'Unknown'),
                'category': details.get('category', 'Unknown'),
                'aum_millions': details.get('aum_millions', 0),
                'avg_volume': details.get('avg_volume', 0)
            })
        
        return info
    
    def force_full_update(self):
        """Fuerza actualización completa de todo el universo"""
        print("🚀 Actualización completa del universo...")
        self.update_sp500(force=True)
        self.update_etfs(force=True)
        return self.build_combined_universe()

# Singleton para uso global
_ticker_manager = None

def get_ticker_manager():
    global _ticker_manager
    if _ticker_manager is None:
        _ticker_manager = TickerManager()
    return _ticker_manager