import pandas as pd
import numpy as np
from datetime import datetime
from sklearn.ensemble import RandomForestClassifier
import pickle
import os

class SmartMoneyAnalyzer:
    def __init__(self, db):
        self.db = db
        self.model = self.load_or_create_model()
        
    def load_or_create_model(self):
        """Carga modelo ML o crea uno nuevo"""
        model_path = 'data/success_predictor.pkl'
        
        if os.path.exists(model_path):
            with open(model_path, 'rb') as f:
                return pickle.load(f)
        
        # Modelo inicial simple
        return RandomForestClassifier(n_estimators=100, random_state=42)
    
    def calculate_features(self, option_row, ticker_stats):
        """Calcula features para el modelo de ML"""
        features = {}
        
        # 1. Métricas de volumen
        features['vol_oi_ratio'] = option_row.get('vol_oi_ratio', 0)
        features['volume_vs_avg'] = (option_row.get('volume', 0) / 
                                    (ticker_stats['avg_volume'] + 1))
        features['dollar_volume'] = option_row.get('volume_dollar', 0)
        
        # 2. Métricas de precio
        features['spread_pct'] = option_row.get('spread_pct', 1)
        features['moneyness'] = (option_row.get('underlying', 0) / 
                                option_row.get('strike', 1))
        
        # 3. Griegas (si disponibles)
        features['delta_abs'] = abs(option_row.get('delta', 0.5))
        features['gamma'] = option_row.get('gamma', 0.05)
        
        # 4. Temporal
        features['days_to_exp'] = option_row.get('days_to_expiry', 30)
        
        return features
    
    def calculate_success_rate(self, features, signals):
        """
        Calcula tasa de éxito estimada basada en:
        - Modelo ML entrenado con histórico
        - Señales cualitativas
        """
        # Score base del modelo (0-1)
        X = pd.DataFrame([features])
        ml_prob = self.model.predict_proba(X)[0][1] if hasattr(self.model, 'predict_proba') else 0.5
        
        # Bonus por señales cualitativas
        bonus = 0
        
        # Señal 1: Volumen inusual alto
        if features['vol_oi_ratio'] > 5:
            bonus += 0.15
        elif features['vol_oi_ratio'] > 2:
            bonus += 0.08
        
        # Señal 2: Volumen en $ alto
        if features['dollar_volume'] > 500000:
            bonus += 0.10
        
        # Señal 3: Spread ajustado (urgencia)
        if features['spread_pct'] < 2:
            bonus += 0.05
        
        # Señal 4: Cerca de ATM (más líquido)
        if 0.95 <= features['moneyness'] <= 1.05:
            bonus += 0.05
        
        # Combinar
        success_rate = min(ml_prob + bonus, 0.95)  # Cap en 95%
        
        return success_rate
    
    def analyze_opportunity(self, option_row):
        """Analiza una opción individual"""
        ticker = option_row['ticker']
        
        # Obtener estadísticas históricas
        ticker_stats = self.db.get_recent_volume_stats(ticker)
        
        # Calcular features
        features = self.calculate_features(option_row, ticker_stats)
        
        # Verificar alineación con congresistas
        congress_data = self.db.get_congress_activity(ticker)
        
        # Verificar alineación institucional
        inst_data = {'accumulating': False}  # Simplificado
        
        # Detectar señal dark pool indirecta
        dark_pool_signal = self.detect_dark_pool_signature(option_row, ticker_stats)
        
        # Calcular tasa de éxito
        signals = {
            'high_volume': features['vol_oi_ratio'] > 3,
            'high_dollar': features['dollar_volume'] > 100000,
            'congress_active': congress_data['active'],
            'congress_bullish': congress_data['bullish'],
            'dark_pool_hint': dark_pool_signal
        }
        
        success_rate = self.calculate_success_rate(features, signals)
        
        # Calcular score compuesto (0-10)
        score = 0
        reasons = []
        
        if success_rate >= 0.70:
            score += 4
            reasons.append(f"✅ Tasa éxito {success_rate:.0%}")
        
        if signals['high_volume']:
            score += 2
            reasons.append(f"📊 Vol/OI: {features['vol_oi_ratio']:.1f}x")
        
        if signals['high_dollar']:
            score += 1
            reasons.append(f"💰 ${features['dollar_volume']:,.0f}")
        
        if signals['congress_active'] and signals['congress_bullish']:
            score += 2
            reasons.append("🏛️ Congresistas comprando")
        
        if dark_pool_signal:
            score += 1
            reasons.append("🌊 Firma Dark Pool")
        
        return {
            'ticker': ticker,
            'type': option_row['type'],
            'strike': option_row['strike'],
            'expiration': option_row['expiration'],
            'score': score,
            'success_rate': success_rate,
            'signals': reasons,
            'features': features,
            'congress': signals['congress_active'] and signals['congress_bullish'],
            'institutional': inst_data['accumulating'],
            'dark_pool': dark_pool_signal,
            'current_price': option_row['lastPrice'],
            'underlying': option_row['underlying']
        }
    
    def detect_dark_pool_signature(self, option_row, ticker_stats):
        """
        Detecta huellas de dark pool basado en:
        - Cambio de precio sin volumen previo
        - Prints tardíos
        - Desbalance bid/ask
        """
        # Simplificado - en producción compararía con tape time/sales
        volume_spike = option_row.get('volume', 0) > ticker_stats['avg_volume'] * 3
        price_jump = option_row.get('spread_pct', 0) < 1  # Spread ajustado rápido
        
        return volume_spike and price_jump
    
    def scan_all_options(self, df_options):
        """Escanea todas las opciones y genera alertas"""
        alerts = []
        
        print(f"🔍 Analizando {len(df_options)} opciones...")
        
        for _, row in df_options.iterrows():
            try:
                analysis = self.analyze_opportunity(row)
                
                # Solo alertas con >70% tasa de éxito y score >= 7
                if analysis['success_rate'] >= 0.70 and analysis['score'] >= 7:
                    alert_id = self.db.save_alert(analysis)
                    analysis['id'] = alert_id
                    alerts.append(analysis)
                    print(f"🚨 ALERTA: {analysis['ticker']} {analysis['type']} "
                          f"Score:{analysis['score']} Éxito:{analysis['success_rate']:.0%}")
                
            except Exception as e:
                continue
        
        # Ordenar por score
        alerts.sort(key=lambda x: x['score'], reverse=True)
        
        return alerts[:10]  # Top 10 máximo