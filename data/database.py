import sqlite3
import pandas as pd
from datetime import datetime
from contextlib import contextmanager
import json

class OptionsDatabase:
    def __init__(self, db_path='data/options.db'):
        self.db_path = db_path
        self.init_db()
    
    @contextmanager
    def get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()
    
    def init_db(self):
        """Crea tablas si no existen"""
        with self.get_conn() as conn:
            # Tabla de opciones históricas
            conn.execute('''
                CREATE TABLE IF NOT EXISTS options_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    ticker TEXT NOT NULL,
                    option_type TEXT CHECK(option_type IN ('CALL', 'PUT')),
                    strike REAL NOT NULL,
                    expiration DATE NOT NULL,
                    volume INTEGER,
                    open_interest INTEGER,
                    last_price REAL,
                    bid REAL,
                    ask REAL,
                    implied_vol REAL,
                    delta REAL,
                    gamma REAL,
                    theta REAL,
                    vega REAL,
                    underlying_price REAL,
                    volume_dollar REAL,
                    days_to_expiry INTEGER
                )
            ''')
            
            # Tabla de trades de congresistas
            conn.execute('''
                CREATE TABLE IF NOT EXISTS congress_trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    reported_date DATE,
                    politician TEXT,
                    ticker TEXT,
                    transaction_type TEXT,  -- BUY, SELL
                    asset_type TEXT,        -- Stock, Option
                    amount_min REAL,
                    amount_max REAL,
                    description TEXT,
                    scraped_date DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Tabla de holdings institucionales (13F)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS institutional_holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    cik TEXT,
                    fund_name TEXT,
                    ticker TEXT,
                    shares INTEGER,
                    value REAL,
                    quarter DATE,
                    change_pct REAL
                )
            ''')
            
            # Tabla de alertas generadas
            conn.execute('''
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    ticker TEXT,
                    option_type TEXT,
                    strike REAL,
                    expiration DATE,
                    score REAL,
                    success_rate REAL,
                    signals TEXT,  -- JSON
                    congress_alignment BOOLEAN,
                    institutional_alignment BOOLEAN,
                    dark_pool_signal BOOLEAN,
                    status TEXT DEFAULT 'ACTIVE',  -- ACTIVE, CLOSED, EXPIRED
                    pnl_percent REAL,
                    notes TEXT
                )
            ''')
            
            # Tabla de rendimiento histórico (para ML)
            conn.execute('''
                CREATE TABLE IF NOT EXISTS performance_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id INTEGER,
                    ticker TEXT,
                    entry_price REAL,
                    exit_price REAL,
                    hold_days INTEGER,
                    pnl_percent REAL,
                    success BOOLEAN,
                    market_condition TEXT,
                    FOREIGN KEY (alert_id) REFERENCES alerts(id)
                )
            ''')
            
            # Índices para performance
            conn.execute('CREATE INDEX IF NOT EXISTS idx_options_ticker ON options_data(ticker)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_options_time ON options_data(timestamp)')
            conn.execute('CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status)')
    
    def save_options_batch(self, df):
        """Guarda DataFrame de opciones"""
        if df.empty:
            return
        
        with self.get_conn() as conn:
            for _, row in df.iterrows():
                conn.execute('''
                    INSERT INTO options_data 
                    (ticker, option_type, strike, expiration, volume, open_interest,
                     last_price, bid, ask, implied_vol, delta, underlying_price,
                     volume_dollar, days_to_expiry)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    row.get('ticker'), row.get('type'), row.get('strike'),
                    row.get('expiration'), row.get('volume'), row.get('openInterest'),
                    row.get('lastPrice'), row.get('bid'), row.get('ask'),
                    row.get('impliedVolatility'), row.get('delta'), row.get('underlying'),
                    row.get('volume_dollar'), row.get('days_to_expiry')
                ))
    
    def get_recent_volume_stats(self, ticker, days=30):
        """Obtiene estadísticas de volumen reciente para baseline"""
        query = '''
            SELECT AVG(volume) as avg_vol, AVG(volume_dollar) as avg_dollar,
                   STDDEV(volume) as std_vol
            FROM options_data
            WHERE ticker = ? AND timestamp > datetime('now', '-{} days')
        '''.format(days)
        
        with self.get_conn() as conn:
            result = conn.execute(query, (ticker,)).fetchone()
            return {
                'avg_volume': result['avg_vol'] or 0,
                'avg_dollar': result['avg_dollar'] or 0,
                'std_volume': result['std_vol'] or 1
            }
    
    def save_congress_trade(self, trade_data):
        """Guarda trade de congresista"""
        with self.get_conn() as conn:
            conn.execute('''
                INSERT INTO congress_trades 
                (reported_date, politician, ticker, transaction_type, asset_type,
                 amount_min, amount_max, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                trade_data.get('date'), trade_data.get('politician'),
                trade_data.get('ticker'), trade_data.get('type'),
                trade_data.get('asset_type'), trade_data.get('amount_min'),
                trade_data.get('amount_max'), trade_data.get('description')
            ))
    
    def get_congress_activity(self, ticker, days=30):
        """Verifica si hay actividad reciente de congresistas en el ticker"""
        query = '''
            SELECT COUNT(*) as count, 
                   SUM(CASE WHEN transaction_type = 'BUY' THEN 1 ELSE -1 END) as net_direction
            FROM congress_trades
            WHERE ticker = ? AND reported_date > date('now', '-{} days')
        '''.format(days)
        
        with self.get_conn() as conn:
            result = conn.execute(query, (ticker,)).fetchone()
            return {
                'active': result['count'] > 0,
                'count': result['count'],
                'bullish': result['net_direction'] > 0 if result['net_direction'] else False
            }
    
    def save_alert(self, alert_data):
        """Guarda nueva alerta"""
        with self.get_conn() as conn:
            cursor = conn.execute('''
                INSERT INTO alerts 
                (ticker, option_type, strike, expiration, score, success_rate,
                 signals, congress_alignment, institutional_alignment, dark_pool_signal)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                alert_data['ticker'], alert_data['type'], alert_data['strike'],
                alert_data['expiration'], alert_data['score'], alert_data['success_rate'],
                json.dumps(alert_data['signals']), alert_data.get('congress', False),
                alert_data.get('institutional', False), alert_data.get('dark_pool', False)
            ))
            return cursor.lastrowid
    
    def get_active_alerts(self):
        """Obtiene alertas activas"""
        with self.get_conn() as conn:
            cursor = conn.execute('''
                SELECT * FROM alerts 
                WHERE status = 'ACTIVE' 
                ORDER BY score DESC, created_at DESC
            ''')
            return [dict(row) for row in cursor.fetchall()]
    
    def get_performance_stats(self, days=90):
        """Estadísticas de rendimiento para cálculo de tasa de éxito"""
        query = '''
            SELECT AVG(CASE WHEN success THEN 1.0 ELSE 0.0 END) as win_rate,
                   AVG(pnl_percent) as avg_return,
                   COUNT(*) as total_trades
            FROM performance_log
            WHERE entry_date > date('now', '-{} days')
        '''.format(days)
        
        with self.get_conn() as conn:
            result = conn.execute(query).fetchone()
            return {
                'win_rate': result['win_rate'] or 0,
                'avg_return': result['avg_return'] or 0,
                'total_trades': result['total_trades'] or 0
            }