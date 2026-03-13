import os
from datetime import time, timedelta

# Directorio base
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')

# Horario mercado NYSE (convertido a hora española)
# España: UTC+1 (CET) o UTC+2 (CEST en verano)
# NY: UTC-5 (EST) o UTC-4 (EDT en verano)
# Diferencia: 6 horas (invierno) o 6 horas (verano)

MARKET_OPEN_SPAIN = time(15, 30)  # 9:30 AM NY = 3:30 PM España
MARKET_CLOSE_SPAIN = time(22, 0)  # 4:00 PM NY = 10:00 PM España
PRE_MARKET_SPAIN = time(14, 0)    # 8:00 AM NY

# Universo: Todos los tickers S&P 500
# Se cargará dinámicamente desde Wikipedia
SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

# Parámetros de filtrado
MIN_SUCCESS_RATE = 0.70  # 70% tasa de éxito mínima
MIN_VOLUME_DOLLAR = 100000  # $100k mínimo
MIN_SCORE = 7  # Score mínimo para alerta

# Configuración análisis
LOOKBACK_DAYS = 90  # Días para backtest
MAX_POSITIONS_PER_DAY = 5  # Máximo alertas por día

# APIs (rellenar en secrets.py)
TELEGRAM_TOKEN = None
TELEGRAM_CHAT_ID = None
POLYGON_KEY = None  # Opcional, para datos premium