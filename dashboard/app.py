from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO
import sqlite3
import json
from datetime import datetime, timedelta
import threading
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'tu-clave-secreta'
socketio = SocketIO(app, cors_allowed_origins="*")

class DashboardServer:
    def __init__(self, db_path='data/options.db'):
        self.db_path = db_path
    
    def get_db_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def get_stats(self):
        """Estadísticas generales"""
        conn = self.get_db_connection()
        
        # Alertas hoy
        today = datetime.now().strftime('%Y-%m-%d')
        alerts_today = conn.execute(
            "SELECT COUNT(*) FROM alerts WHERE date(created_at) = ?", 
            (today,)
        ).fetchone()[0]
        
        # Tasa de éxito histórica
        win_rate = conn.execute("""
            SELECT AVG(CASE WHEN success THEN 1.0 ELSE 0.0 END) 
            FROM performance_log
        """).fetchone()[0] or 0
        
        # Mejor trade
        best_trade = conn.execute("""
            SELECT ticker, pnl_percent FROM performance_log 
            ORDER BY pnl_percent DESC LIMIT 1
        """).fetchone()
        
        conn.close()
        
        return {
            'alerts_today': alerts_today,
            'win_rate': f"{win_rate:.1%}",
            'best_trade': f"{best_trade['ticker']} ({best_trade['pnl_percent']:+.1f}%)" if best_trade else "N/A",
            'system_status': 'ONLINE',
            'last_update': datetime.now().strftime('%H:%M:%S')
        }
    
    def get_active_alerts(self):
        """Alertas activas actuales"""
        conn = self.get_db_connection()
        rows = conn.execute("""
            SELECT * FROM alerts 
            WHERE status = 'ACTIVE' 
            ORDER BY score DESC, created_at DESC
            LIMIT 20
        """).fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_congress_activity(self):
        """Actividad reciente de congresistas"""
        conn = self.get_db_connection()
        rows = conn.execute("""
            SELECT * FROM congress_trades 
            WHERE scraped_date > datetime('now', '-7 days')
            ORDER BY reported_date DESC
            LIMIT 10
        """).fetchall()
        conn.close()
        
        return [dict(row) for row in rows]

server = DashboardServer()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stats')
def api_stats():
    return jsonify(server.get_stats())

@app.route('/api/alerts')
def api_alerts():
    return jsonify(server.get_active_alerts())

@app.route('/api/congress')
def api_congress():
    return jsonify(server.get_congress_activity())

@socketio.on('connect')
def handle_connect():
    print('Cliente conectado')
    socketio.emit('update', server.get_stats())

def background_updater():
    """Envía actualizaciones en tiempo real"""
    while True:
        socketio.emit('update', server.get_stats())
        time.sleep(30)  # Actualizar cada 30 segundos

if __name__ == '__main__':
    # Iniciar thread de actualización
    updater_thread = threading.Thread(target=background_updater)
    updater_thread.daemon = True
    updater_thread.start()
    
    # Iniciar servidor
    socketio.run(app, host='0.0.0.0', port=5000, debug=False)