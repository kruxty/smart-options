import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import numpy as np
import time
import sys
import os

class YahooOptionsScraper:
    """
    Scraper de opciones desde Yahoo Finance
    Optimizado para Raspberry Pi: procesa en lotes con pausas
    """
    
    def __init__(self, db, tickers_list=None):
        """
        Args:
            db: Instancia de OptionsDatabase
            tickers_list: Lista de tickers a procesar (opcional)
        """
        self.db = db
        self.tickers_list = tickers_list or []
        self.batch_size = 50  # Procesar en lotes de 50
        self.request_delay = 1.5  # Segundos entre requests
        self.batch_delay = 10  # Segundos entre lotes
        self.max_retries = 3  # Reintentos por ticker
        
    def set_tickers(self, tickers_list):
        """Actualiza lista de tickers dinámicamente"""
        self.tickers_list = tickers_list
        print(f"📋 Scraper configurado con {len(tickers_list)} tickers")
    
    def scrape_ticker(self, ticker, retry=0):
        """
        Obtiene datos de opciones para un ticker específico
        Con manejo de errores y reintentos
        """
        try:
            stock = yf.Ticker(ticker)
            
            # Verificar si tiene opciones disponibles
            expirations = stock.options
            if not expirations or len(expirations) == 0:
                return pd.DataFrame()
            
            # Obtener precio actual del subyacente
            hist = stock.history(period="5d")
            if hist.empty:
                return pd.DataFrame()
            
            underlying_price = hist['Close'].iloc[-1]
            
            all_options = []
            current_time = datetime.now()
            
            # Procesar próximas 4 expiraciones (1-2 meses típicamente)
            for exp_date in expirations[:4]:
                try:
                    chain = stock.option_chain(exp_date)
                    exp_dt = datetime.strptime(exp_date, '%Y-%m-%d')
                    days_to_exp = (exp_dt - current_time).days
                    
                    # Saltar si ya expiró o expira hoy
                    if days_to_exp < 1:
                        continue
                    
                    # Procesar CALLs
                    if not chain.calls.empty:
                        calls = chain.calls.copy()
                        calls['ticker'] = ticker
                        calls['type'] = 'CALL'
                        calls['expiration'] = exp_date
                        calls['expiration_dt'] = exp_dt
                        calls['underlying'] = underlying_price
                        calls['days_to_expiry'] = days_to_exp
                        all_options.append(calls)
                    
                    # Procesar PUTs
                    if not chain.puts.empty:
                        puts = chain.puts.copy()
                        puts['ticker'] = ticker
                        puts['type'] = 'PUT'
                        puts['expiration'] = exp_date
                        puts['expiration_dt'] = exp_dt
                        puts['underlying'] = underlying_price
                        puts['days_to_expiry'] = days_to_exp
                        all_options.append(puts)
                    
                except Exception as e:
                    # Error en fecha específica, continuar con siguiente
                    continue
            
            if not all_options:
                return pd.DataFrame()
            
            # Combinar todas las opciones
            result = pd.concat(all_options, ignore_index=True)
            
            # Calcular métricas clave para análisis
            result = self._calculate_metrics(result)
            
            # Filtrar solo opciones líquidas (evitar ilíquidas)
            result = self._filter_liquid(result)
            
            return result
            
        except Exception as e:
            if retry < self.max_retries:
                time.sleep(2)
                return self.scrape_ticker(ticker, retry + 1)
            return pd.DataFrame()
    
    def _calculate_metrics(self, df):
        """Calcula métricas adicionales para análisis"""
        # Volumen en dólares (volumen * precio * 100 contratos)
        df['volume_dollar'] = df['volume'] * df['lastPrice'] * 100
        
        # Spread porcentual
        df['spread'] = df['ask'] - df['bid']
        df['spread_pct'] = (df['spread'] / df['lastPrice'].replace(0, np.nan)) * 100
        
        # Precio medio y urgencia
        df['mid_price'] = (df['ask'] + df['bid']) / 2
        df['urgencia'] = (df['lastPrice'] - df['bid']) / df['spread'].replace(0, 0.01)
        df['urgencia'] = df['urgencia'].clip(0, 1)  # Normalizar 0-1
        
        # Ratio Volumen/Open Interest (señal de actividad fresca)
        df['vol_oi_ratio'] = df['volume'] / df['openInterest'].replace(0, np.nan)
        
        # Moneyness (qué tan ITM/OTM está)
        df['moneyness'] = df['underlying'] / df['strike']
        
        # Distancia al dinero en porcentaje
        df['distancia_atm_pct'] = abs(df['moneyness'] - 1) * 100
        
        # Griegas si no están disponibles
        if 'delta' not in df.columns or df['delta'].isna().all():
            df['delta'] = self._estimate_delta(df)
        
        return df
    
    def _estimate_delta(self, df):
        """
        Estima delta aproximado cuando no está disponible
        Basado en moneyness simplificado
        """
        deltas = []
        for _, row in df.iterrows():
            if row['type'] == 'CALL':
                if row['moneyness'] > 1.05:  # ITM
                    delta = 0.7 + (row['moneyness'] - 1) * 2
                elif row['moneyness'] < 0.95:  # OTM
                    delta = 0.3 - (1 - row['moneyness']) * 2
                else:  # ATM
                    delta = 0.5
                delta = min(max(delta, 0.01), 0.99)  # Bounds
            else:  # PUT
                if row['moneyness'] < 0.95:  # ITM para puts
                    delta = -0.7 - (1 - row['moneyness']) * 2
                elif row['moneyness'] > 1.05:  # OTM para puts
                    delta = -0.3 + (row['moneyness'] - 1) * 2
                else:
                    delta = -0.5
                delta = max(min(delta, -0.01), -0.99)  # Bounds
            
            deltas.append(delta)
        
        return deltas
    
    def _filter_liquid(self, df):
        """Filtra opciones ilíquidas para reducir ruido"""
        # Mínimo volumen para considerar
        min_volume = 5
        
        # Mínimo open interest
        min_oi = 50
        
        # Máximo spread (evitar opciones sin liquidez)
        max_spread_pct = 50  # 50% de spread máximo
        
        filtered = df[
            (df['volume'] >= min_volume) &
            (df['openInterest'] >= min_oi) &
            (df['spread_pct'] <= max_spread_pct) &
            (df['lastPrice'] > 0.10)  # Evitar opciones casi worthless
        ].copy()
        
        return filtered
    
    def scrape_batch(self, tickers):
        """
        Procesa un lote de tickers con pausas controladas
        """
        all_data = []
        
        for i, ticker in enumerate(tickers):
            print(f"  [{i+1}/{len(tickers)}] {ticker}...", end=" ", flush=True)
            
            df = self.scrape_ticker(ticker)
            
            if not df.empty:
                all_data.append(df)
                self.db.save_options_batch(df)
                print(f"✓ {len(df)} opciones")
            else:
                print("✗ sin datos")
            
            # Pausa entre requests
            time.sleep(self.request_delay)
            
            # Pausa larga cada 10 tickers
            if (i + 1) % 10 == 0 and i < len(tickers) - 1:
                print(f"    ⏸️ Pausa de {self.batch_delay}s...")
                time.sleep(self.batch_delay)
        
        if all_data:
            return pd.concat(all_data, ignore_index=True)
        return pd.DataFrame()
    
    def scrape_all(self, tickers_list=None):
        """
        Método principal: procesa todos los tickers en lotes
        Args:
            tickers_list: Lista opcional (usa self.tickers_list si no se proporciona)
        """
        tickers = tickers_list or self.tickers_list
        
        if not tickers:
            raise ValueError("No hay lista de tickers configurada")
        
        print(f"\n🚀 Iniciando scrapeo de {len(tickers)} tickers")
        print(f"   Lote size: {self.batch_size}")
        print(f"   Delay entre requests: {self.request_delay}s")
        print(f"   Delay entre lotes: {self.batch_delay}s")
        
        # Dividir en lotes
        batches = [
            tickers[i:i + self.batch_size] 
            for i in range(0, len(tickers), self.batch_size)
        ]
        
        all_results = []
        
        for batch_num, batch in enumerate(batches, 1):
            print(f"\n📦 LOTE {batch_num}/{len(batches)} ({len(batch)} tickers)")
            print("-" * 50)
            
            result = self.scrape_batch(batch)
            
            if not result.empty:
                all_results.append(result)
                print(f"✅ Lote {batch_num}: {len(result)} opciones acumuladas")
            
            # Pausa entre lotes (excepto último)
            if batch_num < len(batches):
                pause = self.batch_delay * 2  # Pausa más larga entre lotes
                print(f"\n⏸️ Pausa entre lotes ({pause}s)...")
                time.sleep(pause)
        
        # Resultado final
        if all_results:
            final_df = pd.concat(all_results, ignore_index=True)
            
            print(f"\n{'='*70}")
            print("✅ SCRAPEO COMPLETADO")
            print(f"{'='*70}")
            print(f"Total opciones: {len(final_df)}")
            print(f"Tickers cubiertos: {final_df['ticker'].nunique()}")
            print(f"Calls: {len(final_df[final_df['type']=='CALL'])}")
            print(f"Puts: {len(final_df[final_df['type']=='PUT'])}")
            
            # Top por volumen
            top_volume = final_df.nlargest(5, 'volume_dollar')[['ticker', 'type', 'strike', 'volume_dollar']]
            print(f"\n🏆 Top 5 por volumen ($):")
            for _, row in top_volume.iterrows():
                print(f"   {row['ticker']} {row['type']} ${row['strike']}: ${row['volume_dollar']:,.0f}")
            
            return final_df
        
        return pd.DataFrame()
    
    def get_ticker_stats(self, ticker):
        """Obtiene estadísticas rápidas de un ticker para verificación"""
        try:
            stock = yf.Ticker(ticker)
            info = stock.info
            
            return {
                'ticker': ticker,
                'name': info.get('shortName', 'N/A'),
                'price': info.get('currentPrice', info.get('regularMarketPrice', 0)),
                'market_cap': info.get('marketCap', 0),
                'avg_volume': info.get('averageVolume', 0),
                'has_options': len(stock.options) > 0 if hasattr(stock, 'options') else False
            }
        except:
            return {'ticker': ticker, 'error': 'No disponible'}

# Función de utilidad para testing
if __name__ == "__main__":
    from data.database import OptionsDatabase
    
    print("🧪 Test de YahooOptionsScraper")
    
    db = OptionsDatabase()
    scraper = YahooOptionsScraper(db)
    
    # Test con tickers de ejemplo
    test_tickers = ['SPY', 'AAPL', 'TSLA']
    scraper.set_tickers(test_tickers)
    
    result = scraper.scrape_all()
    
    if not result.empty:
        print(f"\n✅ Test exitoso: {len(result)} opciones")
        print(result[['ticker', 'type', 'strike', 'volume', 'vol_oi_ratio']].head())
    else:
        print("\n❌ Test fallido")