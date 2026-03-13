# scripts/reset_and_update.py
import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.ticker_manager import get_ticker_manager

print("🧹 BORRANDO CACHE Y FORZANDO ACTUALIZACIÓN COMPLETA")
print("=" * 60)

# Borrar fichero de universo
universe_file = 'data/universe.json'
if os.path.exists(universe_file):
    os.remove(universe_file)
    print(f"✅ Borrado: {universe_file}")

# Forzar actualización
manager = get_ticker_manager()
tickers = manager.force_full_update()

print("\n" + "=" * 60)
print(f"✅ ACTUALIZACIÓN COMPLETADA")
print(f"Total tickers: {len(tickers)}")

# Verificar S&P 500
sp500 = [t for t in tickers if manager.get_ticker_info(t)['in_sp500']]
print(f"S&P 500: {len(sp500)} tickers")

if len(sp500) < 400:
    print("❌ ERROR: S&P 500 incompleto!")
else:
    print("✅ S&P 500 completo")