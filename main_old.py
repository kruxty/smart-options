#!/usr/bin/env python3
import schedule
import time
import asyncio
from datetime import datetime, time as dt_time
import pytz
import sys
import os

# Añadir directorio al path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.settings import MARKET_OPEN_SPAIN, MARKET_CLOSE_SPAIN
from config.tickers import SP500_TICKERS
from data.database import OptionsDatabase
from scrapers.yahoo_options import YahooOptionsScraper
from scrapers.congress_trades import CongressScraper
from analysis.smart_money import SmartMoneyAnalyzer
from alerts.telegram_bot import AlertManager
from dashboard.app import DashboardServer

class SmartOptionsSystem:
    def __init__(self):
        print("🚀 Iniciando Smart Money Options System...")
        
        # Inicializar componentes
        self.db = OptionsDatabase()
        self.scraper = YahooOptionsScraper(self.db)
        self.analyzer = SmartMoneyAnalyzer(self.db)
        self.congress = CongressScraper(self.db)
        self.alerts = AlertManager(
            token=os.getenv('TELEGRAM_TOKEN'),
            chat_id=os.getenv('TELEGRAM_CHAT_ID')
        )
        
        # Cargar tickers S&P 500
        self.tickers = SP500_TICKERS
        print(f"📈 {len(self.tickers)} tickers cargados")
        
        # Estado
        self.is_running = False
        self.daily_alert_count = 0
        
    def is_market_open(self):
        """Verifica si el mercado está abierto (hora española)"""
        now = datetime.now().time()
        weekday = datetime.now().weekday()
        
        # Lunes = 0, Viernes = 4
        if weekday > 4:
            return False
        
        return MARKET_OPEN_SPAIN <= now <= MARKET_CLOSE_SPAIN
    
    def job_scan_market(self):
        """Job principal: escanear mercado"""
        if not self.is_market_open():
            print(f"⏸️ Mercado cerrado ({datetime.now().strftime('%H:%M')} CET)")
            return
        
        if self.daily_alert_count >= 5:
            print("🛑 Límite de alertas diarias alcanzado (5)")
            return
        
        print(f"\n{'='*60}")
        print(f"🔍 Escaneo iniciado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} CET")
        print(f"{'='*60}")
        
        try:
            # 1. Scrapear opciones (lotes de 50 para no saturar Raspberry Pi)
            print("📥 Obteniendo datos de opciones...")
            df_options = self.scraper.scrape_all_sp500(self.tickers[:200])  # Top 200 primero
            
            if df_options.empty:
                print("⚠️ No se obtuvieron datos")
                return
            
            print(f"✅ {len(df_options)} opciones analizadas")
            
            # 2. Analizar oportunidades
            print("🧠 Analizando oportunidades Smart Money...")
            alerts = self.analyzer.scan_all_options(df_options)
            
            # 3. Enviar alertas de alta calidad (>70%)
            high_quality = [a for a in alerts if a['success_rate'] >= 0.70]
            
            print(f"🎯 {len(high_quality)} alertas >70% éxito encontradas")
            
            for alert in high_quality:
                if self.daily_alert_count >= 5:
                    break
                    
                asyncio.run(self.alerts.send_alert(alert))
                self.daily_alert_count += 1
                time.sleep(2)  # Evitar flood
            
            print(f"✅ Escaneo completado. Alertas hoy: {self.daily_alert_count}")
            
        except Exception as e:
            print(f"❌ Error en escaneo: {e}")
            import traceback
            traceback.print_exc()
    
    def job_update_congress(self):
        """Actualizar datos de congresistas"""
        print("🏛️ Actualizando trades de congresistas...")
        try:
            df = self.congress.scrape_recent_trades(days_back=7)
            print(f"✅ {len(df)} trades actualizados")
        except Exception as e:
            print(f"⚠️ Error congresistas: {e}")
    
    def job_daily_reset(self):
        """Resetear contadores diarios"""
        self.daily_alert_count = 0
        print("🌅 Nuevo día - Contadores reseteados")
    
    def run_scheduler(self):
        """Programar tareas"""
        print("⏰ Configurando scheduler...")
        
        # Horario España (CET/CEST)
        # Mercado NY: 9:30 AM - 4:00 PM ET = 3:30 PM - 10:00 PM España
        
        schedule.every(15).minutes.do(self.job_scan_market)
        schedule.every().day.at("14:30").do(self.job_daily_reset)  # Antes de pre-market
        schedule.every().day.at("15:30").do(self.job_scan_market)  # Apertura
        schedule.every(6).hours.do(self.job_update_congress)
        
        print("✅ Scheduler configurado:")
        print("   • Escaneo cada 15 min (3:30 PM - 10:00 PM CET)")
        print("   • Actualización congresistas cada 6h")
        print("   • Reset diario a las 2:30 PM")
        
        # Ejecutar loop
        self.is_running = True
        while self.is_running:
            schedule.run_pending()
            time.sleep(60)
    
    def run_dashboard(self):
        """Iniciar panel web en segundo plano"""
        from threading import Thread
        from dashboard.app import app, socketio
        
        def start_server():
            print("🌐 Iniciando dashboard en http://0.0.0.0:5000")
            socketio.run(app, host='0.0.0.0', port=5000, debug=False)
        
        server_thread = Thread(target=start_server)
        server_thread.daemon = True
        server_thread.start()

if __name__ == "__main__":
    system = SmartOptionsSystem()
    
    # Iniciar dashboard web
    system.run_dashboard()
    
    # Iniciar scheduler principal
    try:
        system.run_scheduler()
    except KeyboardInterrupt:
        print("\n🛑 Sistema detenido por usuario")
        system.is_running = False