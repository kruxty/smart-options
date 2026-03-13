import telegram
from telegram.ext import Updater, CommandHandler
import asyncio
from datetime import datetime

class AlertManager:
    def __init__(self, token, chat_id):
        self.token = token
        self.chat_id = chat_id
        self.bot = telegram.Bot(token=token) if token else None
        
    async def send_alert(self, alert):
        """Envía alerta de alta probabilidad"""
        if not self.bot:
            print(f"ALERTA (simulación): {alert}")
            return
        
        emoji = "🎯" if alert['score'] >= 9 else "🚨" if alert['score'] >= 8 else "⚠️"
        
        message = f"""
{emoji} *OPORTUNIDAD SMART MONEY* {emoji}

📈 *{alert['ticker']}* {alert['type']} ${alert['strike']:.2f}
📅 Vencimiento: {alert['expiration']}
⭐ Score: {alert['score']}/10
🎯 Tasa Éxito: {alert['success_rate']:.0%}

💰 Precio: ${alert['current_price']:.2f} | Spot: ${alert['underlying']:.2f}

🔍 *Señales:*
{chr(10).join(['• ' + s for s in alert['signals']])}

{'🏛️ *Alineación Congresistas*' if alert['congress'] else ''}
{'🏦 *Acumulación Institucional*' if alert['institutional'] else ''}
{'🌊 *Firma Dark Pool*' if alert['dark_pool'] else ''}

⏰ {datetime.now().strftime('%H:%M:%S')} CET
        """
        
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode='Markdown',
                disable_notification=alert['score'] < 8
            )
        except Exception as e:
            print(f"Error enviando alerta: {e}")
    
    def start_bot(self):
        """Inicia bot para comandos manuales"""
        if not self.token:
            return
            
        updater = Updater(self.token, use_context=True)
        dp = updater.dispatcher
        
        dp.add_handler(CommandHandler("status", self.cmd_status))
        dp.add_handler(CommandHandler("alerts", self.cmd_alerts))
        
        updater.start_polling()
    
    def cmd_status(self, update, context):
        """Comando /status"""
        update.message.reply_text("✅ Sistema activo - Esperando oportunidades >70%")
    
    def cmd_alerts(self, update, context):
        """Comando /alerts - muestra alertas activas"""
        # Obtener de BD y mostrar
        update.message.reply_text("📊 Consultando alertas...")