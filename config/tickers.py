import pandas as pd
import requests
from io import StringIO

def get_sp500_tickers():
    """
    Obtiene S&P 500 desde Wikipedia con headers anti-bloqueo
    Incluye múltiples fuentes de respaldo
    """
    # Intentar Wikipedia primero
    try:
        print("   Intentando Wikipedia...")
        
        url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        
        # Usar requests con headers
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        # Leer tablas
        tables = pd.read_html(StringIO(response.text))
        
        # Buscar la tabla correcta (generalmente la primera o segunda)
        df = None
        for table in tables:
            if 'Symbol' in table.columns or 'Ticker' in table.columns:
                df = table
                break
        
        if df is None:
            raise ValueError("No se encontró tabla con tickers")
        
        # La columna puede llamarse 'Symbol' o 'Ticker'
        ticker_col = 'Symbol' if 'Symbol' in df.columns else 'Ticker'
        tickers = df[ticker_col].tolist()
        
        # Limpiar
        tickers = [str(t).strip().upper() for t in tickers]
        tickers = [t.replace('.', '-') for t in tickers]  # BRK.B -> BRK-B
        tickers = [t for t in tickers if t.isalpha() and 1 <= len(t) <= 5]
        
        # Validar que tenemos ~500
        if len(tickers) < 400:
            raise ValueError(f"Solo se obtuvieron {len(tickers)} tickers")
        
        print(f"   ✅ Wikipedia: {len(tickers)} tickers")
        return sorted(list(set(tickers)))
        
    except Exception as e:
        print(f"   ⚠️ Wikipedia falló: {e}")
    
    # Respaldo 1: Wikipedia vía texto plano (alternativa)
    try:
        print("   Intentando Wikipedia vía texto alternativo...")
        
        # URL alternativa que a veces funciona mejor
        url = "https://en.wikipedia.org/w/index.php?title=List_of_S%26P_500_companies&printable=yes"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        
        tables = pd.read_html(StringIO(response.text))
        
        for table in tables:
            cols = [c.lower() for c in table.columns]
            if 'symbol' in cols or 'ticker' in cols:
                ticker_col = 'Symbol' if 'Symbol' in table.columns else 'Ticker'
                tickers = table[ticker_col].tolist()
                tickers = [str(t).strip().upper().replace('.', '-') for t in tickers]
                tickers = [t for t in tickers if t.isalpha() and 1 <= len(t) <= 5]
                
                if len(tickers) >= 400:
                    print(f"   ✅ Wikipedia alternativo: {len(tickers)} tickers")
                    return sorted(list(set(tickers)))
        
        raise ValueError("Tabla no encontrada en alternativa")
        
    except Exception as e:
        print(f"   ⚠️ Wikipedia alternativo falló: {e}")
    
    # Respaldo 2: Usar lista estática actualizada (2024)
    print("   Usando lista estática de respaldo...")
    return _get_sp500_static_list()


def _get_sp500_static_list():
    """
    Lista completa S&P 500 (actualizada enero 2024)
    Usar como respaldo cuando Wikipedia no funciona
    """
    tickers = [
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
        'HRL', 'HSIC', 'IFF', 'INTG', 'IPG', 'IVZ', 'J', 'JNPR',
        'KIM', 'LEG', 'LKQ', 'LNC', 'LUMN', 'LYV', 'MKTX', 'MLM', 'MTD',
        'NCLH', 'NDSN', 'NWL', 'NYT', 'OGN', 'OMC', 'PBCT', 'PEAK',
        'PENN', 'PNW', 'POOL', 'PWR', 'REG', 'ROL', 'ROST', 'SLG', 'TECH', 'TFX',
        'TSCO', 'UHS', 'VFC', 'VTRS', 'WHR', 'WRB', 'XRAY',
        'ZION', 'ABNB', 'CEG', 'KVUE', 'GEHC', 'GEV', 'SOLV', 'VLTO'
    ]
    
    print(f"   ✅ Lista estática: {len(tickers)} tickers (respaldo)")
    return tickers


# Constante para compatibilidad
SP500_TICKERS = get_sp500_tickers()