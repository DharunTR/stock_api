# Stock Market API

A Flask-based REST API for fetching and analyzing stock market data using Yahoo Finance.

## Endpoints

1. **GET /api/company/<symbol>** - Get company information
2. **GET /api/stock/<symbol>** - Get real-time stock data
3. **POST /api/historical** - Get historical market data
4. **POST /api/analysis** - Get analytical insights

## Setup

```bash
pip install -r requirements.txt
python app.py