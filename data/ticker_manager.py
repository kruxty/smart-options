import json
import os
from datetime import datetime, timedelta
from typing import List, Dict
import pandas as pd
import sys

# Importar scrapers
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from scrapers.etf_universe import ETFUniverseScraper

# Importar get_sp500_tickers dinámicamente
import importlib.util
spec = importlib.util.spec_from_file_location("tickers", 
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "tickers.py"))
tickers_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tickers_module)
get_sp500_tickers = tickers_module.get_sp500_tickers


class TickerManager:
    """
    Gestor completo del universo de tickers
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
        """Carga universo desde JSON"""
        if not os.path.exists(self.universe_file):
            return self.create_empty_universe()
        
        try:
            with open(self.universe_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"⚠️ Error cargando universo: {e}")
            return self.create_empty_universe()
    
    def create_empty_universe(self) -> Dict:
        """Crea estructura base"""
        return {
            'metadata': {
                'created_at': datetime.now().isoformat(),
                'version': '2.1',
                'total_tickers': 0
            },
            'sp500': {
                'tickers': [],
                'last_updated': None,
                'count': 0,
                'source': 'none'
            },
            'etfs': {
                'tickers': [],
                'details': {},
                'last_updated': None,
                'count': 0,
                'sources': []
            },
            'combined': []
        }
    
    def save_universe(self, universe: Dict):
        """Guarda universo a JSON"""
        universe['metadata']['updated_at'] = datetime.now().isoformat()
        universe['metadata']['total_tickers'] = len(universe.get('combined', []))
        
        with open(self.universe_file, 'w', encoding='utf-8') as f:
            json.dump(universe, f, indent=2, ensure_ascii=False)
        
        print(f"💾 Universo guardado: {universe['metadata']['total_tickers']} tickers")
    
    def needs_update(self, component: str, max_age_hours: int = 24) -> bool:
        """Verifica si necesita actualización"""
        universe = self.load_universe()
        
        if component == 'sp500':
            last = universe['sp500'].get('last_updated')
            max_age = 168  # 7 días
            count = universe['sp500'].get('count', 0)
            # Forzar actualización si hay menos de 400 tickers
            if count < 400:
                print(f"   ⚠️ S&P 500 incompleto ({count} tickers), forzando actualización")
                return True
        else:
            last = universe['etfs'].get('last_updated')
            max_age = max_age_hours
        
        if not last:
            return True
        
        last_dt = datetime.fromisoformat(last)
        age = datetime.now() - last_dt
        
        return age > timedelta(hours=max_age)
    
    def update_sp500(self, force=False) -> List[str]:
        """
        Actualiza S&P 500 con múltiples intentos
        """
        if not force and not self.needs_update('sp500'):
            print("✅ S&P 500 está actualizado")
            universe = self.load_universe()
            return universe['sp500']['tickers']
        
        print("🔄 Actualizando S&P 500...")
        
        try:
            # Intentar obtener de Wikipedia
            tickers = get_sp500_tickers()
            
            # Validar resultado
            if len(tickers) < 400:
                print(f"   ⚠️ Lista incompleta ({len(tickers)}), usando respaldo")
                tickers = self._get_sp500_backup()
            
            universe = self.load_universe()
            source = 'wikipedia' if len(tickers) > 400 else 'backup'
            
            universe['sp500'] = {
                'tickers': tickers,
                'last_updated': datetime.now().isoformat(),
                'count': len(tickers),
                'source': source
            }
            
            self.save_universe(universe)
            print(f"✅ S&P 500: {len(tickers)} tickers (fuente: {source})")
            
            # Mostrar muestra
            print(f"   Muestra: {', '.join(tickers[:10])}...")
            
            return tickers
            
        except Exception as e:
            print(f"❌ Error crítico: {e}")
            # Último recurso: lista estática
            tickers = self._get_sp500_backup()
            universe = self.load_universe()
            universe['sp500'] = {
                'tickers': tickers,
                'last_updated': datetime.now().isoformat(),
                'count': len(tickers),
                'source': 'emergency_backup'
            }
            self.save_universe(universe)
            return tickers
    
    def _get_sp500_backup(self) -> List[str]:
        """Lista de respaldo completa"""
        # Misma lista que en tickers.py
        return [
            'AAPL', 'MSFT', 'AMZN', 'GOOGL', 'META', 'NVDA', 'TSLA', 'GOOG', 'BRK-B', 'UNH',
            'JNJ', 'XOM', 'JPM', 'V', 'PG', 'HD', 'CVX', 'MA', 'LLY', 'ABBV',
            'MRK', 'PEP', 'KO', 'BAC', 'TMO', 'COST', 'DIS', 'CSCO', 'VZ', 'ADBE',
            'WMT', 'ACN', 'ABT', 'CMCSA', 'CRM', 'DHR', 'NKE', 'TXN', 'NEE', 'BMY',
            'RTX', 'HON', 'QCOM', 'UPS', 'LIN', 'PM', 'LOW', 'ORCL', 'UNP', 'IBM',
            'GS', 'SBUX', 'MS', 'BLK', 'AMD', 'CAT', 'ELV', 'GE', 'MDT', 'CVS',
            'SPGI', 'T', 'AXP', 'INTU', 'LMT', 'AMGN', 'GILD', 'PYPL', 'BKNG', 'C',
            'SYK', 'DE', 'CI', 'MDLZ', 'CB', 'ADI', 'MMC', 'ZTS', 'TMUS', 'ADP',
            'SO', 'DUK', 'NFLX', 'MO', 'BDX', 'EOG', 'PNC', 'TJX', 'CME', 'USB',
            'ITW', 'REGN', 'HUM', 'AON', 'FIS', 'MU', 'CL', 'APD', 'CSX', 'EQIX',
            'ETN', 'SHW', 'OXY', 'FCX', 'EMR', 'HCA', 'FDX', 'GM', 'SLB', 'ATVI',
            'NSC', 'PXD', 'VRTX', 'MCO', 'DG', 'F', 'MAR', 'MPC', 'ECL', 'MNST',
            'NXPI', 'KMB', 'SCHW', 'PSA', 'VLO', 'PSX', 'AEP', 'SNPS', 'KHC', 'ORLY',
            'ADM', 'GIS', 'JCI', 'STZ', 'DXCM', 'FTNT', 'AIG', 'AZO', 'MSCI', 'O',
            'EXC', 'TGT', 'MCK', 'CTAS', 'BIIB', 'IQV', 'PH', 'CDNS', 'TRV', 'SPG',
            'COP', 'PGR', 'MET', 'D', 'KMI', 'AFL', 'ROST', 'ALL', 'PCAR', 'NUE',
            'YUM', 'XEL', 'WELL', 'AMP', 'APTV', 'MSI', 'DLTR', 'CCI', 'SRE', 'IDXX',
            'CNC', 'ED', 'EA', 'WMB', 'CTSH', 'ILMN', 'BK', 'KR', 'PEG', 'RJF',
            'LRCX', 'PRU', 'VRSK', 'WEC', 'DAL', 'HPQ', 'GLW', 'WBD', 'AVB', 'FITB',
            'MTB', 'ZBH', 'RMD', 'GPN', 'ALGN', 'HES', 'TT', 'EFX', 'KEYS', 'TFC',
            'EIX', 'AWK', 'DTE', 'EBAY', 'WST', 'WDC', 'HLT', 'RCL', 'PPG', 'VMC',
            'FAST', 'OKE', 'ES', 'VTR', 'CARR', 'PCG', 'LH', 'STT', 'LYB', 'DLR',
            'KDP', 'CPRT', 'AME', 'ODFL', 'CTVA', 'K', 'ARE', 'EXR', 'LEN', 'HBAN',
            'RF', 'TDY', 'BAX', 'NVR', 'HSY', 'LUV', 'SWK', 'CMI', 'FE', 'AEE',
            'CMS', 'CNP', 'ATO', 'TSN', 'VICI', 'COO', 'FANG', 'PPL', 'EXPD', 'WY',
            'MKC', 'CFG', 'ESS', 'DRI', 'HPE', 'SYY', 'IR', 'FTV', 'GRMN', 'IT',
            'PAYC', 'TRMB', 'WAT', 'IP', 'CLX', 'NTRS', 'ULTA', 'MAA', 'DOV', 'TYL',
            'TDG', 'BBY', 'NDAQ', 'CAG', 'AES', 'DGX', 'NTAP', 'SJM', 'IEX', 'WAB',
            'NEM', 'UDR', 'MGM', 'BXP', 'HST', 'KMX', 'CCL', 'EMN', 'MAS', 'NI',
            'JKHY', 'LVS', 'CF', 'PHM', 'PKG', 'INCY', 'FBHS', 'WRK', 'TPR',
            'HII', 'RL', 'HAS', 'NWSA', 'NWS', 'FOXA', 'FOX', 'DISH', 'VNO', 'PARA',
            'ALK', 'DVN', 'MRO', 'APA', 'MUR', 'RHI', 'PNR', 'AOS', 'CHRW', 'LDOS',
            'NRG', 'NOV', 'FTI', 'HWM', 'ARNC', 'TXT', 'LNT', 'AAL', 'ALLE', 'AVY',
            'BF-B', 'CHD', 'CINF', 'CMA', 'COG', 'CPB', 'CTLT', 'DVA', 'ENPH',
            'ETR', 'EVRG', 'FFIV', 'FMC', 'FRT', 'GEN', 'GPC', 'HIG', 'HOLX', 'HP',
            'HRL', 'HSIC', 'IFF', 'IPG', 'IVZ', 'J', 'JNPR',
            'KIM', 'LEG', 'LKQ', 'LNC', 'LUMN', 'LYV', 'MKTX', 'MLM', 'MTD',
            'NCLH', 'NDSN', 'NWL', 'NYT', 'OGN', 'OMC', 'PBCT', 'PEAK',
            'PENN', 'PNW', 'POOL', 'PWR', 'REG', 'ROL', 'ROST', 'SLG', 'TECH', 'TFX',
            'TSCO', 'UHS', 'VFC', 'VTRS', 'WHR', 'WRB', 'XRAY',
            'ZION', 'ABNB', 'CEG', 'KVUE', 'GEHC', 'GEV', 'SOLV', 'VLTO'
        ]
    
    def update_etfs(self, force=False, min_aum=10, min_volume=50000):
        """
        Actualiza ETFs con filtros más permisivos para obtener más tickers
        """
        if not force and not self.needs_update('etfs'):
            print("✅ ETFs están actualizados")
            universe = self.load_universe()
            return universe['etfs']['tickers']
        
        print("🔄 Actualizando ETFs...")
        
        try:
            scraper = ETFUniverseScraper()
            # Filtros más permisivos para obtener más ETFs
            all_etfs = scraper.get_all_etfs_comprehensive(include_all=True)
            
            if len(all_etfs) < 50:
                print(f"   ⚠️ Pocos ETFs obtenidos ({len(all_etfs)}), usando respaldo")
                all_etfs = self._get_etf_backup()
            
            # Construir diccionario
            etf_details = {etf['ticker']: etf for etf in all_etfs}
            etf_tickers = sorted(list(etf_details.keys()))
            
            universe = self.load_universe()
            universe['etfs'] = {
                'tickers': etf_tickers,
                'details': etf_details,
                'last_updated': datetime.now().isoformat(),
                'count': len(etf_tickers),
                'sources': ['etf.com', 'stockanalysis', 'justetf']
            }
            
            self.save_universe(universe)
            print(f"✅ ETFs: {len(etf_tickers)} tickers")
            
            return etf_tickers
            
        except Exception as e:
            print(f"❌ Error ETFs: {e}")
            etf_tickers = self._get_etf_backup()
            universe = self.load_universe()
            universe['etfs'] = {
                'tickers': etf_tickers,
                'details': {},
                'last_updated': datetime.now().isoformat(),
                'count': len(etf_tickers),
                'sources': ['backup']
            }
            self.save_universe(universe)
            return etf_tickers
    
    def _get_etf_backup(self):
        """ETFs de respaldo"""
        return [
            'SPY', 'IVV', 'VOO', 'VTI', 'QQQ', 'VTV', 'VUG', 'IWB', 'IWF', 'IWD',
            'VO', 'VB', 'VV', 'MGC', 'MGK', 'MGV', 'VXF', 'IWM', 'IWN', 'IWO',
            'XLF', 'XLK', 'XLE', 'XLI', 'XLP', 'XLB', 'XLU', 'XLY', 'XRT', 'XBI',
            'VEA', 'VWO', 'IEFA', 'IEMG', 'VXUS', 'VT', 'VSS', 'SCHF', 'SCZ',
            'GLD', 'IAU', 'SLV', 'USO', 'UNG', 'DBA', 'DBC', 'PDBC', 'GSG',
            'AGG', 'BND', 'VCIT', 'VCSH', 'VGIT', 'VGLT', 'VGSH', 'TLT', 'IEF', 'SHY',
            'LQD', 'HYG', 'EMB', 'BKLN', 'SRLN', 'SJNK', 'VNQ', 'SCHH', 'IYR', 'USRT',
            'VIXY', 'VIXM', 'SVXY', 'UVXY', 'VXX', 'VXZ',
            'SSO', 'UPRO', 'SDS', 'SPXU', 'QLD', 'TQQQ', 'SQQQ', 'PSQ',
            'ARKK', 'ARKQ', 'ARKW', 'ARKG', 'ARKF', 'ARKX', 'BOTZ', 'ROBT', 'AIQ',
            'CIBR', 'HACK', 'SKYY', 'CLOU', 'WCLD', 'IGV', 'SOXX', 'XSD',
            'BITO', 'BITI', 'XBTF',
            'ESGU', 'ESGV', 'SUSA', 'DSI', 'CRBN', 'EAGG',
            'CSPX', 'VUSA', 'IUSA', 'EQQQ', 'EXS1', 'IWDA', 'VWRL', 'SWDA'
        ]
    
    def build_combined_universe(self, max_tickers=None):
        """Combina S&P 500 + ETFs"""
        universe = self.load_universe()
        
        sp500 = set(universe['sp500'].get('tickers', []))
        etfs = set(universe['etfs'].get('tickers', []))
        
        print(f"\n🔨 Construyendo universo...")
        print(f"   S&P 500: {len(sp500)} tickers")
        print(f"   ETFs: {len(etfs)} tickers")
        
        if len(sp500) < 400:
            print(f"   ⚠️ ERROR: S&P 500 tiene solo {len(sp500)} tickers!")
            print(f"   Forzando uso de respaldo...")
            sp500 = set(self._get_sp500_backup())
            print(f"   S&P 500 (respaldo): {len(sp500)} tickers")
        
        combined = sp500 | etfs
        
        # Excluir ETFs duplicados de S&P 500 (excepto principales)
        sp500_etfs = {'SPY', 'IVV', 'VOO'}
        etfs_to_exclude = set()
        for etf in etfs:
            if etf not in sp500_etfs:
                details = universe['etfs'].get('details', {}).get(etf, {})
                name = details.get('name', '').lower()
                if 's&p 500' in name or 'sp500' in name:
                    etfs_to_exclude.add(etf)
        
        combined = combined - etfs_to_exclude
        
        combined_list = sorted(list(combined))
        
        universe['combined'] = combined_list
        universe['metadata']['sp500_count'] = len(sp500)
        universe['metadata']['etf_count'] = len(etfs)
        universe['metadata']['overlap'] = len(sp500 & etfs)
        
        self.save_universe(universe)
        
        return combined_list
    
    def get_universe_for_trading(self, max_tickers=None):
        """Retorna lista para trading"""
        universe = self.load_universe()
        combined = universe.get('combined', [])
        
        if not combined:
            return self.build_combined_universe(max_tickers)
        
        if max_tickers and len(combined) > max_tickers:
            return combined[:max_tickers]
        
        return combined
    
    def get_ticker_info(self, ticker):
        """Retorna información de un ticker"""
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
        """Fuerza actualización completa"""
        print("🚀 Actualización completa...")
        self.update_sp500(force=True)
        self.update_etfs(force=True)
        return self.build_combined_universe()


# Singleton
_ticker_manager = None

def get_ticker_manager():
    global _ticker_manager
    if _ticker_manager is None:
        _ticker_manager = TickerManager()
    return _ticker_manager

def get_full_universe(max_tickers=None, force_update=False):
    """Función de conveniencia"""
    manager = get_ticker_manager()
    
    if force_update:
        return manager.force_full_update()
    
    # Verificar si hay datos suficientes
    universe = manager.load_universe()
    sp500_count = len(universe.get('sp500', {}).get('tickers', []))
    
    if sp500_count < 400:
        print(f"⚠️ S&P 500 incompleto ({sp500_count}), forzando actualización...")
        return manager.force_full_update()
    
    if manager.needs_update('etfs') or manager.needs_update('sp500'):
        manager.update_sp500()
        manager.update_etfs()
        return manager.build_combined_universe(max_tickers)
    
    if not universe.get('combined'):
        return manager.build_combined_universe(max_tickers)
    
    return manager.get_universe_for_trading(max_tickers)

def get_ticker_metadata(ticker):
    """Obtiene metadatos"""
    manager = get_ticker_manager()
    return manager.get_ticker_info(ticker)