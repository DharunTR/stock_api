from flask import Flask, request, jsonify
from flask_cors import CORS
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# ============ HELPER FUNCTIONS ============

def validate_symbol(symbol):
    """Validate if the stock symbol exists"""
    try:
        stock = yf.Ticker(symbol)
        info = stock.info
        if not info or 'regularMarketPrice' not in info:
            return False, None
        return True, stock
    except:
        return False, None

def format_date(date_obj):
    """Format date for JSON response"""
    if isinstance(date_obj, pd.Timestamp):
        return date_obj.strftime('%Y-%m-%d')
    return str(date_obj)

# ============ ENDPOINT 1: COMPANY INFORMATION ============
@app.route('/api/company/<symbol>', methods=['GET'])
def get_company_info(symbol):
    """
    Retrieve detailed company information
    Input: company symbol (e.g., AAPL, MSFT)
    Output: Company details including name, summary, industry, sector, officers
    """
    try:
        # Validate symbol
        is_valid, stock = validate_symbol(symbol.upper())
        if not is_valid:
            return jsonify({
                'error': 'Invalid company symbol',
                'message': f'No company found with symbol {symbol}'
            }), 404
        
        # Get company info
        info = stock.info
        
        # Extract required fields
        company_data = {
            'symbol': symbol.upper(),
            'company_name': info.get('longName', 'N/A'),
            'business_summary': info.get('longBusinessSummary', 'N/A'),
            'industry': info.get('industry', 'N/A'),
            'sector': info.get('sector', 'N/A'),
            'country': info.get('country', 'N/A'),
            'website': info.get('website', 'N/A'),
            'employees': info.get('fullTimeEmployees', 'N/A'),
            'key_officers': []
        }
        
        # Extract key officers (if available)
        if 'companyOfficers' in info:
            for officer in info.get('companyOfficers', [])[:5]:
                company_data['key_officers'].append({
                    'name': officer.get('name', 'N/A'),
                    'title': officer.get('title', 'N/A')
                })
        else:
            # Fallback: Add CEO if available
            ceo = info.get('ceo', 'N/A')
            if ceo != 'N/A':
                company_data['key_officers'].append({
                    'name': ceo,
                    'title': 'Chief Executive Officer'
                })
        
        return jsonify({
            'status': 'success',
            'data': company_data
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500

# ============ ENDPOINT 2: STOCK MARKET DATA ============
@app.route('/api/stock/<symbol>', methods=['GET'])
def get_stock_data(symbol):
    """
    Fetch real-time stock market data
    Input: company symbol (e.g., AAPL, MSFT)
    Output: Current market data including price, change, volume, etc.
    """
    try:
        # Validate symbol
        is_valid, stock = validate_symbol(symbol.upper())
        if not is_valid:
            return jsonify({
                'error': 'Invalid company symbol',
                'message': f'No company found with symbol {symbol}'
            }), 404
        
        # Get current data
        info = stock.info
        history = stock.history(period='1d')
        
        # Get current price and changes
        current_price = info.get('regularMarketPrice', info.get('currentPrice', 0))
        previous_close = info.get('previousClose', 0)
        
        if current_price and previous_close:
            price_change = current_price - previous_close
            percent_change = (price_change / previous_close) * 100 if previous_close != 0 else 0
        else:
            price_change = 0
            percent_change = 0
        
        # Determine market state
        market_state = 'Open' if info.get('marketState') == 'REGULAR' else 'Closed'
        
        # Prepare response
        stock_data = {
            'symbol': symbol.upper(),
            'company_name': info.get('longName', 'N/A'),
            'market_state': market_state,
            'current_price': round(current_price, 2) if current_price else 0,
            'previous_close': round(previous_close, 2) if previous_close else 0,
            'price_change': round(price_change, 2),
            'percent_change': round(percent_change, 2),
            'day_high': info.get('dayHigh', 0),
            'day_low': info.get('dayLow', 0),
            'volume': info.get('volume', 0),
            'avg_volume': info.get('averageVolume', 0),
            'market_cap': info.get('marketCap', 0),
            'pe_ratio': info.get('trailingPE', 0),
            'dividend_yield': info.get('dividendYield', 0),
            'last_updated': datetime.now().isoformat()
        }
        
        return jsonify({
            'status': 'success',
            'data': stock_data
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500

# ============ ENDPOINT 3: HISTORICAL MARKET DATA ============
@app.route('/api/historical', methods=['POST'])
def get_historical_data():
    """
    Return historical market data for specified date range
    Input JSON: {
        "symbol": "AAPL",
        "start_date": "2024-01-01",
        "end_date": "2024-01-31"
    }
    Output: Historical price data with OHLCV
    """
    try:
        data = request.get_json()
        
        # Validate input
        if not data:
            return jsonify({
                'error': 'Invalid request',
                'message': 'JSON payload required'
            }), 400
        
        symbol = data.get('symbol', '').upper()
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        # Validate symbol
        if not symbol:
            return jsonify({
                'error': 'Missing field',
                'message': 'Symbol is required'
            }), 400
        
        # Validate dates
        if not start_date or not end_date:
            return jsonify({
                'error': 'Missing fields',
                'message': 'Both start_date and end_date are required'
            }), 400
        
        # Parse dates
        try:
            start = datetime.strptime(start_date, '%Y-%m-%d')
            end = datetime.strptime(end_date, '%Y-%m-%d')
        except ValueError:
            return jsonify({
                'error': 'Invalid date format',
                'message': 'Use YYYY-MM-DD format'
            }), 400
        
        if start > end:
            return jsonify({
                'error': 'Invalid date range',
                'message': 'Start date must be before end date'
            }), 400
        
        # Fetch historical data
        stock = yf.Ticker(symbol)
        hist_data = stock.history(start=start_date, end=end_date)
        
        if hist_data.empty:
            return jsonify({
                'error': 'No data found',
                'message': f'No historical data for {symbol} in this date range'
            }), 404
        
        # Format historical data
        historical_records = []
        for index, row in hist_data.iterrows():
            historical_records.append({
                'date': format_date(index),
                'open': round(row['Open'], 2),
                'high': round(row['High'], 2),
                'low': round(row['Low'], 2),
                'close': round(row['Close'], 2),
                'volume': int(row['Volume']),
                'adjusted_close': round(row.get('Adj Close', row['Close']), 2)
            })
        
        # Calculate summary statistics
        summary = {
            'total_days': len(historical_records),
            'start_price': historical_records[0]['close'] if historical_records else 0,
            'end_price': historical_records[-1]['close'] if historical_records else 0,
            'highest_price': max([r['high'] for r in historical_records]) if historical_records else 0,
            'lowest_price': min([r['low'] for r in historical_records]) if historical_records else 0,
            'avg_volume': int(np.mean([r['volume'] for r in historical_records])) if historical_records else 0,
            'total_return': ((historical_records[-1]['close'] - historical_records[0]['close']) / 
                           historical_records[0]['close'] * 100) if historical_records and historical_records[0]['close'] != 0 else 0
        }
        
        return jsonify({
            'status': 'success',
            'symbol': symbol,
            'start_date': start_date,
            'end_date': end_date,
            'summary': summary,
            'data': historical_records
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500

# ============ ENDPOINT 4: ANALYTICAL INSIGHTS ============
@app.route('/api/analysis', methods=['POST'])
def get_analytical_insights():
    """
    Perform comprehensive analysis on historical data
    Input JSON: {
        "symbol": "AAPL",
        "start_date": "2024-01-01",
        "end_date": "2024-12-31"
    }
    Output: Actionable insights and analysis
    """
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'error': 'Invalid request',
                'message': 'JSON payload required'
            }), 400
        
        symbol = data.get('symbol', '').upper()
        start_date = data.get('start_date')
        end_date = data.get('end_date')
        
        # Validate inputs
        if not symbol:
            return jsonify({
                'error': 'Missing field',
                'message': 'Symbol is required'
            }), 400
        
        # Fetch historical data
        stock = yf.Ticker(symbol)
        
        # If no dates provided, use last 30 days
        if not start_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        
        if not end_date:
            end_date = datetime.now().strftime('%Y-%m-%d')
        
        hist_data = stock.history(start=start_date, end=end_date)
        
        if hist_data.empty:
            return jsonify({
                'error': 'No data found',
                'message': f'No historical data for {symbol} in this date range'
            }), 404
        
        # ============ PERFORM ANALYSIS ============
        
        # 1. Price Trend Analysis
        hist_data['SMA_20'] = hist_data['Close'].rolling(window=20).mean()
        hist_data['SMA_50'] = hist_data['Close'].rolling(window=50).mean()
        
        latest_price = hist_data['Close'].iloc[-1]
        sma_20 = hist_data['SMA_20'].iloc[-1]
        sma_50 = hist_data['SMA_50'].iloc[-1]
        
        trend = "Bullish" if latest_price > sma_20 > sma_50 else "Bearish" if latest_price < sma_20 < sma_50 else "Neutral"
        
        # 2. Volatility Analysis
        daily_returns = hist_data['Close'].pct_change().dropna()
        volatility = daily_returns.std() * (252 ** 0.5)  # Annualized volatility
        
        volatility_level = "High" if volatility > 0.3 else "Medium" if volatility > 0.15 else "Low"
        
        # 3. Support and Resistance Levels
        recent_data = hist_data.tail(20)
        support = recent_data['Low'].min()
        resistance = recent_data['High'].max()
        
        # 4. Moving Average Crossovers
        crossover_signals = []
        if len(hist_data) > 50:
            sma_20_prev = hist_data['SMA_20'].iloc[-2]
            sma_50_prev = hist_data['SMA_50'].iloc[-2]
            
            if sma_20_prev <= sma_50_prev and sma_20 > sma_50:
                crossover_signals.append("Golden Cross (Bullish)")
            elif sma_20_prev >= sma_50_prev and sma_20 < sma_50:
                crossover_signals.append("Death Cross (Bearish)")
        
        # 5. Volume Analysis
        avg_volume = hist_data['Volume'].mean()
        latest_volume = hist_data['Volume'].iloc[-1]
        volume_trend = "Above Average" if latest_volume > avg_volume * 1.2 else "Average" if latest_volume > avg_volume * 0.8 else "Below Average"
        
        # 6. Price Range
        price_range = hist_data['Close'].max() - hist_data['Close'].min()
        current_position = ((latest_price - hist_data['Close'].min()) / price_range * 100) if price_range != 0 else 50
        
        # 7. Returns Analysis
        total_return = ((hist_data['Close'].iloc[-1] - hist_data['Close'].iloc[0]) / 
                       hist_data['Close'].iloc[0] * 100) if hist_data['Close'].iloc[0] != 0 else 0
        
        # Calculate rolling volatility
        rolling_vol = daily_returns.rolling(window=20).std() * (252 ** 0.5)
        current_vol = rolling_vol.iloc[-1] if not rolling_vol.empty else 0
        
        # 8. Generate Insights
        insights = []
        
        # Trend Insight
        if trend == "Bullish":
            insights.append("📈 **Uptrend Identified**: The stock is trading above its moving averages, indicating a strong bullish trend.")
        elif trend == "Bearish":
            insights.append("📉 **Downtrend Identified**: The stock is trading below its moving averages, suggesting a bearish trend.")
        else:
            insights.append("➡️ **Consolidation Phase**: The stock is moving sideways with no clear trend direction.")
        
        # Crossover Insights
        if crossover_signals:
            insights.append(f"📊 **Crossover Signal**: {crossover_signals[0]} detected, which could indicate a potential trend reversal.")
        
        # Volatility Insight
        insights.append(f"⚡ **Volatility Assessment**: {volatility_level} volatility environment ({volatility:.1%} annualized).")
        
        if volatility_level == "High":
            insights.append("⚠️ Expect significant price swings; consider position sizing and stop-loss strategies.")
        elif volatility_level == "Low":
            insights.append("✅ Low volatility suggests stable price movement; suitable for conservative strategies.")
        
        # Volume Insight
        insights.append(f"📊 **Volume Analysis**: Current volume is {volume_trend}.")
        if volume_trend == "Above Average" and trend == "Bullish":
            insights.append("✅ Strong buying interest confirming the uptrend.")
        elif volume_trend == "Above Average" and trend == "Bearish":
            insights.append("⚠️ Strong selling pressure confirming the downtrend.")
        
        # Support/Resistance Insights
        insights.append(f"🛡️ **Key Levels**: Support at ${support:.2f}, Resistance at ${resistance:.2f}.")
        if latest_price - support < (resistance - support) * 0.3:
            insights.append(f"💪 Price is near support level (${support:.2f}); watch for potential bounce.")
        elif resistance - latest_price < (resistance - support) * 0.3:
            insights.append(f"🚀 Price is near resistance level (${resistance:.2f}); watch for breakout or rejection.")
        
        # Position in Range
        if current_position < 30:
            insights.append(f"📉 Price is near the lower end of its range ({current_position:.0f}%); potential buying opportunity.")
        elif current_position > 70:
            insights.append(f"📈 Price is near the upper end of its range ({current_position:.0f}%); potential profit-taking zone.")
        
        # Risk Assessment
        risk_level = "High" if volatility > 0.3 or current_position > 80 or current_position < 20 else "Medium" if volatility > 0.15 else "Low"
        insights.append(f"🎯 **Risk Level**: {risk_level}")
        
        # Recommendation
        if trend == "Bullish" and risk_level != "High":
            recommendation = "BUY"
            recommendation_text = "The stock shows strong bullish momentum with manageable risk levels. Consider entering or adding to positions."
        elif trend == "Bullish" and risk_level == "High":
            recommendation = "BUY (High Risk)"
            recommendation_text = "Bullish trend but with elevated risk. Consider smaller position sizes and wider stop-losses."
        elif trend == "Bearish" and risk_level != "High":
            recommendation = "HOLD/SELL"
            recommendation_text = "Bearish trend detected. Consider reducing exposure or waiting for reversal signals."
        elif trend == "Bearish" and risk_level == "High":
            recommendation = "SELL/AVOID"
            recommendation_text = "Strong bearish trend with high volatility. Consider avoiding or shorting with caution."
        else:
            recommendation = "NEUTRAL"
            recommendation_text = "Sideways market with no clear direction. Wait for a breakout or breakdown before taking action."
        
        # Prepare final response
        analysis_result = {
            'symbol': symbol,
            'analysis_period': {
                'start_date': start_date,
                'end_date': end_date,
                'total_days': len(hist_data)
            },
            'technical_indicators': {
                'current_price': round(latest_price, 2),
                'sma_20': round(sma_20, 2) if not np.isnan(sma_20) else None,
                'sma_50': round(sma_50, 2) if not np.isnan(sma_50) else None,
                'trend': trend,
                'volatility': round(volatility, 3),
                'volatility_level': volatility_level,
                'support_level': round(support, 2),
                'resistance_level': round(resistance, 2),
                'price_position': round(current_position, 1),
                'volume_trend': volume_trend,
                'total_return': round(total_return, 2),
                'crossover_signals': crossover_signals
            },
            'risk_metrics': {
                'risk_level': risk_level,
                'current_volatility': round(current_vol, 3) if not np.isnan(current_vol) else None,
                'price_range': round(price_range, 2)
            },
            'insights': insights,
            'recommendation': {
                'action': recommendation,
                'details': recommendation_text
            },
            'timestamp': datetime.now().isoformat()
        }
        
        return jsonify({
            'status': 'success',
            'data': analysis_result
        }), 200
        
    except Exception as e:
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500

# ============ ERROR HANDLING ============
@app.errorhandler(404)
def not_found(error):
    return jsonify({
        'error': 'Not found',
        'message': 'The requested endpoint does not exist'
    }), 404

@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({
        'error': 'Method not allowed',
        'message': 'HTTP method not supported for this endpoint'
    }), 405

@app.errorhandler(500)
def internal_error(error):
    return jsonify({
        'error': 'Internal server error',
        'message': 'Something went wrong on our end'
    }), 500

# ============ HEALTH CHECK ============
@app.route('/api/health', methods=['GET'])
def health_check():
    """Simple health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    }), 200

# ============ MAIN ============
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)