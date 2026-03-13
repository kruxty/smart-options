#!/usr/bin/env python3
"""
Smart Money Options System v2.2
Sistema completo con TODOS los S&P 500 + ETFs más líquidos automáticamente
"""

import schedule
import time
import asyncio
from datetime import datetime
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.settings import MARKET_OPEN_SPAIN, MARKET_CLOSE_SPAIN
from data.database import OptionsDatabase
from data.ticker_manager import get_ticker_manager, get_full_universe, get_ticker_metadata
from scrapers.yahoo_options import YahooOptionsScraper
from scrapers.congress_trades import CongressScraper
from analysis.smart_money import SmartMoneyAnalyzer
from alerts.telegram_bot import AlertManager


class SmartOptionsSystem:
    def __init__(self):
        print("=" * 70)
        print("🚀 SMART MONEY OPTIONS SYSTEM v2.2")
        print("   Modo: S&P 500 + ETFs Líquidos (Auto-limitado)")
        print("=" * 70)
        print(f"📅 Inicio: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 70)
        
        self.db = OptionsDatabase()
        self.ticker_manager = get_ticker_manager()
        self.tickers = []
        self.universe_updated_today = False
        
        self.scraper = None
        self.analyzer = SmartMoneyAnalyzer(self.db)
        self.congress = CongressScraper(self.db)
        self.alerts = AlertManager(
            token=os.getenv('TELEGRAM_TOKEN'),
            chat_id=os.getenv('TELEGRAM_CHAT_ID')
        )
        
        self.is_running = False
        self.daily_alert_count = 0
        self.daily_scan_count = 0
        
        # Límites automáticos según hardware
        self.abs_max_tickers = 800  # Límite absoluto de seguridad
        self.optimal_tickers = 500  # Óptimo para Raspberry Pi
        
    def initialize_universe(self):
        """
        Inicializa universo con lógica de liquidez automática
        Obtiene TODOS pero selecciona solo los más líquidos para trading
        """
        print("\n" + "=" * 70)
        print("📊 INICIALIZANDO UNIVERSO (Con filtro de liquidez automático)")
        print("=" * 70)
        
        # Verificar si ya se actualizó hoy
        universe = self.ticker_manager.load_universe()
        last_etf_update = universe.get('etfs', {}).get('last_updated')
        
        needs_update = True
        if last_etf_update:
            last_date = datetime.fromisoformat(last_etf_update).date()
            today = datetime.now().date()
            if last_date == today:
                needs_update = False
                print(f"✅ Universo ya actualizado hoy ({last_etf_update[:10]})")
        
        if needs_update:
            print("🔄 Actualización diaria requerida...")
            print("⚠️ Esto puede tomar 5-10 minutos la primera vez...")
            
            print("\n📈 Descargando S&P 500 (503 tickers)...")
            self.ticker_manager.update_sp500()
            
            print("\n📊 Descargando TODOS los ETFs disponibles...")
            print("   Fuentes: ETF.com + StockAnalysis + JustETF")
            self.ticker_manager.update_etfs()
            
            print("\n🔨 Construyendo universo completo...")
            # Primero construimos TODOS para tenerlos en la base de datos
            all_tickers = self.ticker_manager.build_combined_universe(max_tickers=None)
            print(f"   Total disponible: {len(all_tickers)} tickers")
            
            # Luego seleccionamos los más líquidos para trading
            self.tickers = self.select_most_liquid(all_tickers, limit=self.optimal_tickers)
            self.universe_updated_today = True
        else:
            print("📂 Cargando universo existente...")
            all_tickers = self.ticker_manager.get_universe_for_trading(max_tickers=None)
            print(f"   Total en base de datos: {len(all_tickers)} tickers")
            
            # Seleccionar líquidos
            self.tickers = self.select_most_liquid(all_tickers, limit=self.optimal_tickers)
        
        # Inicializar scraper
        self.scraper = YahooOptionsScraper(self.db, self.tickers)
        
        # Estadísticas
        self.print_universe_stats()
        
        return self.tickers
    
    def select_most_liquid(self, all_tickers, limit=500):
        """
        Selecciona los tickers más líquidos basado en:
        1. S&P 500 (siempre incluidos, son líquidos)
        2. ETFs por AUM (Assets Under Management)
        3. ETFs por volumen estimado
        4. Diversidad de categorías
        """
        print(f"\n💧 Seleccionando {limit} tickers más líquidos...")
        
        universe = self.ticker_manager.load_universe()
        sp500_set = set(universe['sp500'].get('tickers', []))
        etf_details = universe.get('etfs', {}).get('details', {})
        
        # Separar S&P 500 y ETFs
        sp500_tickers = [t for t in all_tickers if t in sp500_set]
        etf_tickers = [t for t in all_tickers if t not in sp500_set]
        
        print(f"   • S&P 500: {len(sp500_tickers)} (siempre incluidos)")
        
        # Scorear ETFs por liquidez
        scored_etfs = []
        for ticker in etf_tickers:
            score = 0
            info = etf_details.get(ticker, {})
            
            # 1. AUM (más importante) - 0-100 puntos
            aum = info.get('aum_millions', 0)
            if aum > 10000:  # >$10B
                score += 100
            elif aum > 1000:  # >$1B
                score += 80
            elif aum > 500:   # >$500M
                score += 60
            elif aum > 100:   # >$100M
                score += 40
            elif aum > 50:    # >$50M
                score += 20
            else:
                score += max(0, aum / 10)  # 0-5 puntos
            
            # 2. Volumen estimado - 0-50 puntos
            volume = info.get('avg_volume', 0)
            if volume > 10000000:  # >$10M diario
                score += 50
            elif volume > 1000000:   # >$1M
                score += 40
            elif volume > 500000:    # >$500k
                score += 30
            elif volume > 100000:    # >$100k
                score += 20
            else:
                score += max(0, volume / 10000)  # 0-10 puntos
            
            # 3. Bonus por categoría estratégica
            category = info.get('category', '').lower()
            strategic_cats = ['equity', 'large cap', 'sector', 'commodity', 'bonds', 'inverse', 'leveraged']
            if any(cat in category for cat in strategic_cats):
                score += 15
            
            # 4. Bonus por expense ratio bajo (más eficiente)
            er = info.get('expense_ratio', 0.01)
            if er < 0.001:  # <0.10%
                score += 10
            elif er < 0.005:  # <0.50%
                score += 5
            
            scored_etfs.append({
                'ticker': ticker,
                'score': score,
                'aum': aum,
                'volume': volume,
                'category': info.get('category', 'Unknown'),
                'name': info.get('name', 'Unknown')[:40]
            })
        
        # Ordenar por score descendente
        scored_etfs.sort(key=lambda x: x['score'], reverse=True)
        
        # Calcular cuántos ETFs podemos incluir
        etf_slots = max(0, limit - len(sp500_tickers))
        selected_etfs = scored_etfs[:etf_slots]
        
        # Construir lista final
        final_tickers = sp500_tickers + [e['ticker'] for e in selected_etfs]
        
        # Log de selección
        print(f"   • ETFs seleccionados: {len(selected_etfs)}")
        print(f"\n🏆 Top 10 ETFs por liquidez:")
        for i, etf in enumerate(selected_etfs[:10], 1):
            print(f"   {i:2d}. {etf['ticker']:5s} Score:{etf['score']:3.0f} "
                  f"AUM:${etf['aum']:>8,.0f}M Vol:${etf['volume']:>10,.0f}")
        
        # Estadísticas por categoría
        from collections import Counter
        categories = [e['category'] for e in selected_etfs]
        cat_counts = Counter(categories)
        
        print(f"\n📊 Distribución ETFs seleccionados:")
        for cat, count in cat_counts.most_common(6):
            print(f"   • {cat}: {count}")
        
        # Guardar selección en metadatos
        universe['selected_for_trading'] = {
            'count': len(final_tickers),
            'sp500': len(sp500_tickers),
            'etfs': len(selected_etfs),
            'selected_at': datetime.now().isoformat(),
            'criteria': 'liquidity_score'
        }
        self.ticker_manager.save_universe(universe)
        
        return sorted(final_tickers)
    
    def print_universe_stats(self):
        """Imprime estadísticas del universo final"""
        sp500_count = len([t for t in self.tickers if get_ticker_metadata(t)['in_sp500']])
        etf_count = len([t for t in self.tickers if get_ticker_metadata(t)['is_etf']])
        
        print("\n" + "=" * 70)
        print("✅ UNIVERSO FINAL PARA TRADING")
        print("=" * 70)
        print(f"TOTAL: {len(self.tickers)} tickers (optimizado para Raspberry Pi)")
        print(f"  • S&P 500: {sp500_count} (100% incluidos)")
        print(f"  • ETFs líquidos: {etf_count}")
        print(f"  • Descartados por ilíquidos: ~{2500 - len(self.tickers)}")
        
        if len(self.tickers) <= self.optimal_tickers:
            print(f"\n✅ Configuración óptima para Raspberry Pi")
            print(f"   Tiempo estimado por escaneo: 8-12 minutos")
        else:
            print(f"\n⚠️ Advertencia: {len(self.tickers)} tickers puede ser lento")
            print(f"   Considera reducir a {self.optimal_tickers}")
        
        print("=" * 70)
    
    def is_market_open(self):
        """Verifica si mercado está abierto"""
        now = datetime.now().time()
        weekday = datetime.now().weekday()
        
        if weekday > 4:
            return False
        
        return MARKET_OPEN_SPAIN <= now <= MARKET_CLOSE_SPAIN
    
    def job_scan_market(self):
        """Escaneo de mercado"""
        if not self.is_market_open():
            current_time = datetime.now().strftime('%H:%M')
            print(f"⏸️ Mercado cerrado ({current_time} CET)")
            return
        
        if self.daily_alert_count >= 5:
            print("🛑 Límite de 5 alertas diarias alcanzado")
            return
        
        self.daily_scan_count += 1
        
        print(f"\n{'='*70}")
        print(f"🔍 ESCANEO #{self.daily_scan_count} - {datetime.now().strftime('%H:%M:%S')}")
        print(f"{'='*70}")
        print(f"📊 Analizando {len(self.tickers)} tickers líquidos...")
        
        try:
            df_options = self.scraper.scrape_all(self.tickers)
            
            if df_options.empty:
                print("⚠️ No se obtuvieron datos")
                return
            
            print(f"\n✅ {len(df_options)} opciones recolectadas")
            print(f"   De {df_options['ticker'].nunique()} tickers")
            
            calls = len(df_options[df_options['type']=='CALL'])
            puts = len(df_options[df_options['type']=='PUT'])
            print(f"   Calls: {calls} | Puts: {puts}")
            
            # Top volumen
            top_vol = df_options.nlargest(3, 'volume_dollar')
            print(f"\n🏆 Top volumen:")
            for _, row in top_vol.iterrows():
                print(f"   {row['ticker']} {row['type']} ${row['strike']}: "
                      f"${row['volume_dollar']:,.0f}")
            
            # Análisis
            print(f"\n🧠 Analizando patrones Smart Money...")
            alerts = self.analyzer.scan_all_options(df_options)
            
            high_quality = [a for a in alerts if a['success_rate'] >= 0.70]
            print(f"\n🎯 {len(high_quality)} alertas >70% éxito")
            
            # Enviar
            sent = 0
            for alert in high_quality[:5]:
                if self.daily_alert_count >= 5:
                    break
                
                asyncio.run(self.alerts.send_alert(alert))
                self.daily_alert_count += 1
                sent += 1
                time.sleep(2)
            
            print(f"\n✅ Escaneo completado en {datetime.now().strftime('%H:%M:%S')}")
            print(f"   Alertas enviadas: {sent}")
            print(f"   Total hoy: {self.daily_alert_count}/5")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
    
    def job_update_congress(self):
        """Actualizar congresistas"""
        print(f"\n🏛️ Actualizando congresistas...")
        try:
            df = self.congress.scrape_recent_trades(days_back=7)
            print(f"✅ {len(df)} trades")
        except Exception as e:
            print(f"⚠️ Error: {e}")
    
    def job_daily_reset(self):
        """Reset diario"""
        print(f"\n{'='*70}")
        print("🌅 NUEVO DÍA - RESETEO")
        print(f"{'='*70}")
        
        self.daily_alert_count = 0
        self.daily_scan_count = 0
        self.universe_updated_today = False
        
        print("✅ Contadores reseteados")
        print("🔄 Actualizando universo con selección de liquidez...")
        
        self.tickers = self.initialize_universe()
        
        print(f"\n⏰ Próximo escaneo: 15:30 CET")
        print(f"{'='*70}")
    
    def run_dashboard(self):
        """Iniciar dashboard"""
        from threading import Thread
        from dashboard.app import app, socketio
        
        def start_server():
            print("🌐 Dashboard: http://0.0.0.0:5000")
            socketio.run(app, host='0.0.0.0', port=5000, debug=False)
        
        server_thread = Thread(target=start_server)
        server_thread.daemon = True
        server_thread.start()
        time.sleep(3)
    
    def run_scheduler(self):
        """Scheduler"""
        print("\n" + "=" * 70)
        print("⏰ SCHEDULER")
        print("=" * 70)
        
        schedule.every().day.at("14:00").do(self.job_daily_reset)
        schedule.every(6).hours.do(self.job_update_congress)
        
        # Frecuencia según cantidad de tickers
        if len(self.tickers) > 600:
            print("   Modo: escaneo cada 20 minutos (muchos tickers)")
            schedule.every(20).minutes.do(self.job_scan_market)
        elif len(self.tickers) > 400:
            print("   Modo: escaneo cada 15 minutos")
            schedule.every(15).minutes.do(self.job_scan_market)
        else:
            print("   Modo: escaneo cada 10 minutos (pocos tickers)")
            schedule.every(10).minutes.do(self.job_scan_market)
        
        # Escaneos en horarios clave
        schedule.every().day.at("15:30").do(self.job_scan_market)
        schedule.every().day.at("16:00").do(self.job_scan_market)
        schedule.every().day.at("18:00").do(self.job_scan_market)
        schedule.every().day.at("20:00").do(self.job_scan_market)
        schedule.every().day.at("21:45").do(self.job_scan_market)
        
        print("✅ Tareas programadas")
        print("=" * 70)
        
        self.is_running = True
        
        if self.is_market_open():
            self.job_scan_market()
        else:
            print(f"\n⏸️ Esperando apertura...")
        
        print("\n" + "=" * 70)
        print("✅ SISTEMA OPERATIVO")
        print(f"   Tickers monitoreados: {len(self.tickers)}")
        print("=" * 70)
        
        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(60)
            except KeyboardInterrupt:
                print("\n🛑 Detenido")
                self.is_running = False
            except Exception as e:
                print(f"❌ Error: {e}")
                time.sleep(60)


def main():
    try:
        system = SmartOptionsSystem()
        system.initialize_universe()
        system.run_dashboard()
        system.run_scheduler()
    except Exception as e:
        print(f"\n💥 Error fatal: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()