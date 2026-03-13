import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import numpy as np
import time

class YahooOptionsScraper:
    def __init__(self, db):
        self.db = db
        self.batch_size = 50  # Procesar en lotes para no sobrecargar
        
    def scrape_ticker(self, ticker):
        """Obtiene datos de opciones para un ticker"""
        try:
            stock = yf.Ticker(ticker)
            
            # Verificar si tiene opciones
            expirations = stock.options
            if not expirations or len(expirations) == 0:
                return pd.DataFrame()
            
            # Precio actual del subyacente
            hist = stock.history(period="1d")
            if hist.empty:
                return pd.DataFrame()
            underlying_price = hist['Close'].iloc[-1]
            
            all_options = []
            
            # Procesar próximas 4 expiraciones
            for exp_date in expirations[:4]:
                try:
                    chain = stock.option_chain(exp_date)
                    exp_dt = datetime.strptime(exp_date, '%Y-%m-%d')
                    days_to_exp = (exp_dt - datetime.now()).days
                    
                    # Procesar calls y puts
                    for opt_type, df in [('CALL', chain.calls), ('PUT', chain.puts)]:
                        if df.empty:
                            continue
                            
                        df = df.copy()
                        df['ticker'] = ticker
                        df['type'] = opt_type
                        df['expiration'] = exp_date
                        df['underlying'] = underlying_price
                        df['days_to_expiry'] = days_to_exp
                        
                        # Calcular métricas clave
                        df['volume_dollar'] = df['volume'] * df['lastPrice'] * 100
                        df['spread_pct'] = (df['ask'] - df['bid']) / df['lastPrice'] * 100
                        df['vol_oi_ratio'] = df['volume'] / df['openInterest'].replace(0, np.nan)
                        
                        # Delta aproximado si no está disponible
                        if 'delta' not in df.columns:
                            # Aproximación simple basada en moneyness
                            if opt_type == 'CALL':
                                df['delta'] = np.where(
                                    df['strike'] < underlying_price, 0.6,
                                    np.where(df['strike'] > underlying_price, 0.4, 0.5)
                                )
                            else:
                                df['delta'] = np.where(
                                    df['strike'] > underlying_price, -0.6,
                                    np.where(df['strike'] < underlying_price, -0.4, -0.5)
                                )
                        
                        all_options.append(df)
                        
                except Exception as e:
                    print(f"Error en {ticker} {exp_date}: {e}")
                    continue
            
            if all_options:
                result = pd.concat(all_options, ignore_index=True)
                # Filtrar solo opciones líquidas
                result = result[result['volume'] >= 10]
                result = result[result['openInterest'] >= 100]
                return result
            
            return pd.DataFrame()
            
        except Exception as e:
            print(f"Error general en {ticker}: {e}")
            return pd.DataFrame()
    
    def scrape_batch(self, tickers):
        """Procesa un lote de tickers"""
        all_data = []
        
        for i, ticker in enumerate(tickers):
            print(f"[{i+1}/{len(tickers)}] Scraping {ticker}...")
            
            df = self.scrape_ticker(ticker)
            if not df.empty:
                all_data.append(df)
                self.db.save_options_batch(df)
            
            # Pausa para no ser bloqueado
            time.sleep(1.5)
            
            # Pausa larga cada 10 tickers
            if (i + 1) % 10 == 0:
                print("⏸️ Pausa de 10 segundos...")
                time.sleep(10)
        
        if all_data:
            return pd.concat(all_data, ignore_index=True)
        return pd.DataFrame()
    
    def scrape_all_sp500(self, tickers_list):
        """Procesa todos los tickers S&P 500 en lotes"""
        print(f"🚀 Iniciando scrapeo de {len(tickers_list)} tickers...")
        
        # Dividir en lotes
        batches = [tickers_list[i:i + self.batch_size] 
                  for i in range(0, len(tickers_list), self.batch_size)]
        
        all_results = []
        for batch_num, batch in enumerate(batches, 1):
            print(f"\n📦 Lote {batch_num}/{len(batches)} ({len(batch)} tickers)")
            result = self.scrape_batch(batch)
            if not result.empty:
                all_results.append(result)
            
            # Pausa entre lotes
            if batch_num < len(batches):
                print("⏸️ Pausa entre lotes (30s)...")
                time.sleep(30)
        
        if all_results:
            final_df = pd.concat(all_results, ignore_index=True)
            print(f"\n✅ Completado: {len(final_df)} opciones recolectadas")
            return final_df
        
        return pd.DataFrame()