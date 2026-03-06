"""
Configuration loaded from environment variables.
Sectorized asset universe for the Financial Terminal.
"""

import os
from dotenv import load_dotenv

load_dotenv()

FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")
GNEWS_API_KEY = os.getenv("GNEWS_API_KEY", "")
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# ══════════════════════════════════════════════════════
#  SECTORIZED ASSET UNIVERSE
# ══════════════════════════════════════════════════════

SECTORS = {
    "crypto": {
        "label": "Crypto",
        "icon": "₿",
        "description": "Digital assets & cryptocurrencies",
    },
    "indices": {
        "label": "Indices",
        "icon": "IDX",
        "description": "Major global stock indices",
    },
    "stocks": {
        "label": "Stocks",
        "icon": "EQ",
        "description": "Top US equities by market cap",
    },
    "commodities": {
        "label": "Commodities",
        "icon": "CMD",
        "description": "Precious metals, energy & raw materials",
    },
    "fixed_income": {
        "label": "Fixed Income",
        "icon": "FI",
        "description": "Treasury yields & bond ETFs",
    },
    "etfs": {
        "label": "ETFs & Funds",
        "icon": "ETF",
        "description": "Exchange-traded & sector funds",
    },
}

TRACKED_ASSETS = {
    # ── CRYPTO ─────────────────────────────────────────
    "BTC":   {"yfinance": "BTC-USD",  "name": "Bitcoin",    "type": "crypto",  "sector": "crypto"},
    "ETH":   {"yfinance": "ETH-USD",  "name": "Ethereum",   "type": "crypto",  "sector": "crypto"},
    "SOL":   {"yfinance": "SOL-USD",  "name": "Solana",     "type": "crypto",  "sector": "crypto"},
    "ADA":   {"yfinance": "ADA-USD",  "name": "Cardano",    "type": "crypto",  "sector": "crypto"},
    "AVAX":  {"yfinance": "AVAX-USD", "name": "Avalanche",  "type": "crypto",  "sector": "crypto"},
    "LINK":  {"yfinance": "LINK-USD", "name": "Chainlink",  "type": "crypto",  "sector": "crypto"},
    "DOT":   {"yfinance": "DOT-USD",  "name": "Polkadot",   "type": "crypto",  "sector": "crypto"},
    "XRP":   {"yfinance": "XRP-USD",  "name": "XRP",        "type": "crypto",  "sector": "crypto"},

    # ── INDICES ────────────────────────────────────────
    "SP500":   {"yfinance": "^GSPC",  "name": "S&P 500",            "type": "index",  "sector": "indices"},
    "NASDAQ":  {"yfinance": "^IXIC",  "name": "NASDAQ Composite",   "type": "index",  "sector": "indices"},
    "DOW":     {"yfinance": "^DJI",   "name": "Dow Jones",          "type": "index",  "sector": "indices"},
    "RUSSELL": {"yfinance": "^RUT",   "name": "Russell 2000",       "type": "index",  "sector": "indices"},
    "VIX":     {"yfinance": "^VIX",   "name": "CBOE Volatility",    "type": "index",  "sector": "indices"},
    "FTSE":    {"yfinance": "^FTSE",  "name": "FTSE 100",           "type": "index",  "sector": "indices"},

    # ── STOCKS (Mega-Cap US) ──────────────────────────
    "AAPL":  {"yfinance": "AAPL",  "name": "Apple",          "type": "stock", "sector": "stocks"},
    "MSFT":  {"yfinance": "MSFT",  "name": "Microsoft",      "type": "stock", "sector": "stocks"},
    "NVDA":  {"yfinance": "NVDA",  "name": "NVIDIA",         "type": "stock", "sector": "stocks"},
    "GOOGL": {"yfinance": "GOOGL", "name": "Alphabet",       "type": "stock", "sector": "stocks"},
    "AMZN":  {"yfinance": "AMZN",  "name": "Amazon",         "type": "stock", "sector": "stocks"},
    "TSLA":  {"yfinance": "TSLA",  "name": "Tesla",          "type": "stock", "sector": "stocks"},
    "META":  {"yfinance": "META",  "name": "Meta Platforms",  "type": "stock", "sector": "stocks"},
    "JPM":   {"yfinance": "JPM",   "name": "JPMorgan Chase",  "type": "stock", "sector": "stocks"},

    # ── COMMODITIES ───────────────────────────────────
    "GOLD":     {"yfinance": "GC=F", "name": "Gold Futures",     "type": "commodity", "sector": "commodities"},
    "SILVER":   {"yfinance": "SI=F", "name": "Silver Futures",   "type": "commodity", "sector": "commodities"},
    "OIL_WTI":  {"yfinance": "CL=F", "name": "Crude Oil WTI",   "type": "commodity", "sector": "commodities"},
    "OIL_BRENT":{"yfinance": "BZ=F", "name": "Brent Crude",     "type": "commodity", "sector": "commodities"},
    "NATGAS":   {"yfinance": "NG=F", "name": "Natural Gas",     "type": "commodity", "sector": "commodities"},
    "COPPER":   {"yfinance": "HG=F", "name": "Copper Futures",  "type": "commodity", "sector": "commodities"},

    # ── FIXED INCOME ──────────────────────────────────
    "US10Y":  {"yfinance": "^TNX",  "name": "US 10-Year Yield", "type": "yield",  "sector": "fixed_income"},
    "US2Y":   {"yfinance": "^IRX",  "name": "US 13-Week T-Bill","type": "yield",  "sector": "fixed_income"},
    "US30Y":  {"yfinance": "^TYX",  "name": "US 30-Year Yield", "type": "yield",  "sector": "fixed_income"},
    "TLT":    {"yfinance": "TLT",   "name": "20+ Yr Treasury ETF","type": "bond_etf","sector": "fixed_income"},
    "AGG":    {"yfinance": "AGG",   "name": "US Aggregate Bond", "type": "bond_etf","sector": "fixed_income"},
    "HYG":    {"yfinance": "HYG",   "name": "High Yield Corp",  "type": "bond_etf","sector": "fixed_income"},

    # ── ETFs & FUNDS ──────────────────────────────────
    "SPY":   {"yfinance": "SPY",   "name": "SPDR S&P 500",     "type": "etf", "sector": "etfs"},
    "QQQ":   {"yfinance": "QQQ",   "name": "Invesco QQQ",      "type": "etf", "sector": "etfs"},
    "IWM":   {"yfinance": "IWM",   "name": "iShares Russell 2000","type": "etf","sector": "etfs"},
    "VTI":   {"yfinance": "VTI",   "name": "Vanguard Total Market","type": "etf","sector": "etfs"},
    "ARKK":  {"yfinance": "ARKK",  "name": "ARK Innovation",    "type": "etf", "sector": "etfs"},
    "XLF":   {"yfinance": "XLF",   "name": "Financial Select",  "type": "etf", "sector": "etfs"},
    "XLE":   {"yfinance": "XLE",   "name": "Energy Select",     "type": "etf", "sector": "etfs"},
    "XLK":   {"yfinance": "XLK",   "name": "Technology Select", "type": "etf", "sector": "etfs"},
}

# Helper: get assets by sector
def get_sector_symbols(sector: str) -> list[str]:
    """Return list of symbols belonging to a sector."""
    return [s for s, cfg in TRACKED_ASSETS.items() if cfg.get("sector") == sector]

# News search queries per asset
NEWS_QUERIES = {
    "BTC": "Bitcoin OR BTC OR cryptocurrency",
    "ETH": "Ethereum OR ETH",
    "SOL": "Solana OR SOL crypto",
    "ADA": "Cardano OR ADA crypto",
    "AVAX": "Avalanche AVAX crypto",
    "LINK": "Chainlink LINK crypto",
    "DOT": "Polkadot DOT crypto",
    "XRP": "XRP Ripple crypto",
    "GOLD": "Gold price OR gold futures OR XAU",
    "SILVER": "Silver price OR silver futures",
    "OIL_WTI": "Crude oil WTI price OR oil futures",
    "OIL_BRENT": "Brent crude oil price",
    "NATGAS": "Natural gas price OR natgas futures",
    "COPPER": "Copper price OR copper futures",
    "SP500": "S&P 500 OR stock market OR Wall Street",
    "NASDAQ": "NASDAQ OR tech stocks OR Nasdaq composite",
    "DOW": "Dow Jones OR DJIA OR dow industrial",
    "RUSSELL": "Russell 2000 OR small cap stocks",
    "VIX": "VIX volatility index OR fear index",
    "FTSE": "FTSE 100 OR London stock exchange",
    "AAPL": "Apple stock AAPL",
    "MSFT": "Microsoft stock MSFT",
    "NVDA": "NVIDIA stock NVDA",
    "GOOGL": "Google Alphabet stock GOOGL",
    "AMZN": "Amazon stock AMZN",
    "TSLA": "Tesla stock TSLA",
    "META": "Meta Facebook stock META",
    "JPM": "JPMorgan stock JPM",
    "US10Y": "US 10 year treasury yield",
    "US2Y": "US 2 year treasury yield OR T-bill",
    "US30Y": "US 30 year treasury yield",
    "TLT": "TLT treasury bond ETF",
    "AGG": "AGG aggregate bond ETF",
    "HYG": "HYG high yield bond ETF",
    "SPY": "SPY S&P 500 ETF",
    "QQQ": "QQQ NASDAQ ETF",
    "IWM": "IWM Russell 2000 ETF",
    "VTI": "VTI Vanguard total market ETF",
    "ARKK": "ARKK ARK innovation ETF",
    "XLF": "XLF financial sector ETF",
    "XLE": "XLE energy sector ETF",
    "XLK": "XLK technology sector ETF",
}

# Refresh intervals (seconds)
PRICE_REFRESH = 60
SENTIMENT_REFRESH = 300
TA_REFRESH = 60
