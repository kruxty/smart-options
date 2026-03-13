import pandas as pd
import requests
from data.ticker_manager import get_ticker_manager

def get_sp500_tickers():
    """
    Obtiene S&P 500 desde Wikipedia (mantenido por compatibilidad)
    Ahora el método recomendado es usar TickerManager
    """
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")
        df = tables[0]
        tickers = df['Symbol'].tolist()
        tickers = [t.replace('.', '-') for t in tickers]
        return sorted(list(set(tickers)))
    except Exception as e:
        print(f"Error obteniendo S&P 500: {e}")
        # Lista de respaldo top 100
        return ['AAPL', 'MSFT', 'AMZN', 'GOOGL', 'META', 'NVDA', 'TSLA', 
                'BRK-B', 'UNH', 'JNJ', 'XOM', 'JPM', 'V', 'PG', 'HD']

def get_full_universe(max_tickers=300, force_update=False):
    """
    MÉTODO RECOMENDADO: Obtiene universo completo S&P 500 + ETFs
    
    Args:
        max_tickers: Límite de tickers a retornar (prioriza liquidez)
        force_update: Forzar actualización desde fuentes
    
    Returns:
        Lista de tickers únicos
    """
    manager = get_ticker_manager()
    
    if force_update:
        return manager.force_full_update()
    
    # Verificar si necesita actualización
    if manager.needs_update('etfs') or manager.needs_update('sp500'):
        print("🔄 Detectada actualización pendiente...")
        manager.update_sp500()
        manager.update_etfs()
        return manager.build_combined_universe()
    
    # Cargar existente
    universe = manager.load_universe()
    if not universe.get('combined'):
        return manager.build_combined_universe()
    
    return manager.get_universe_for_trading(max_tickers=max_tickers)

def get_ticker_metadata(ticker):
    """Obtiene metadatos de un ticker específico"""
    manager = get_ticker_manager()
    return manager.get_ticker_info(ticker)

# Constantes para compatibilidad hacia atrás
SP500_TICKERS = get_sp500_tickers()

# Nueva constante recomendada
FULL_UNIVERSE = get_full_universe()