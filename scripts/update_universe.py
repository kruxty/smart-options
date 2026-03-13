#!/usr/bin/env python3
"""
Script standalone para actualizar el universo de tickers
Ejecutar: python scripts/update_universe.py [--force]
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.ticker_manager import get_ticker_manager
import argparse

def main():
    parser = argparse.ArgumentParser(description='Actualiza universo de tickers')
    parser.add_argument('--force', action='store_true', help='Forzar actualización')
    parser.add_argument('--component', choices=['sp500', 'etfs', 'all'], 
                       default='all', help='Componente a actualizar')
    args = parser.parse_args()
    
    manager = get_ticker_manager()
    
    print("=" * 60)
    print("🔄 ACTUALIZADOR DE UNIVERSO SMART MONEY OPTIONS")
    print("=" * 60)
    
    if args.component in ['sp500', 'all']:
        print("\n📈 Actualizando S&P 500...")
        sp500 = manager.update_sp500(force=args.force)
        print(f"   ✅ {len(sp500)} tickers")
    
    if args.component in ['etfs', 'all']:
        print("\n📊 Actualizando ETFs...")
        print("   Fuentes: ETF.com + StockAnalysis + JustETF")
        etfs = manager.update_etfs(force=args.force)
        print(f"   ✅ {len(etfs)} ETFs")
    
    print("\n🔨 Construyendo universo combinado...")
    combined = manager.build_combined_universe()
    
    print("\n" + "=" * 60)
    print("📊 RESUMEN")
    print("=" * 60)
    
    universe = manager.load_universe()
    print(f"Total tickers: {len(combined)}")
    print(f"S&P 500: {len(universe['sp500']['tickers'])}")
    print(f"ETFs: {len(universe['etfs']['tickers'])}")
    print(f"\nTop 10 ETFs por AUM:")
    
    etf_details = universe['etfs'].get('details', {})
    sorted_etfs = sorted(
        etf_details.items(),
        key=lambda x: x[1].get('aum_millions', 0),
        reverse=True
    )[:10]
    
    for ticker, info in sorted_etfs:
        aum = info.get('aum_millions', 0)
        print(f"  {ticker}: ${aum:,.0f}M - {info.get('category', 'N/A')}")
    
    print(f"\n💾 Guardado en: {manager.universe_file}")
    print(f"🕐 Actualizado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    from datetime import datetime
    main()