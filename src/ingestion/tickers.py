"""
Master list of primary liquid Indian equities (NIFTY 50 and key constituents).
All tickers carry the '.NS' suffix for Yahoo Finance compatibility.
"""

TOP_INDIAN_TICKERS = [
    # Financial Services, Banking & Insurance
    "AXISBANK.NS", "BAJAJFINSV.NS", "BAJAJHFL.NS", "BAJAJHLDNG.NS", "BAJFINANCE.NS",
    "BANKBARODA.NS", "CANBK.NS", "CHOLAFIN.NS", "FEDERALBNK.NS", "HDFCAMC.NS",
    "HDFCBANK.NS", "HDFCLIFE.NS", "ICICIBANK.NS", "ICICIGI.NS", "ICICIPRULI.NS",
    "INDUSINDBK.NS", "JIOFIN.NS", "KOTAKBANK.NS", "LICI.NS", "MUTHOOTFIN.NS",
    "PFC.NS", "PNB.NS", "RECLTD.NS", "SBILIFE.NS", "SBIN.NS",
    "SHRIRAMFIN.NS", "UNIONBANK.NS",

    # IT Services & Software
    "COFORGE.NS", "HCLTECH.NS", "INFY.NS", "LTM.NS", "NAUKRI.NS",
    "TCS.NS", "TECHM.NS", "WIPRO.NS",

    # Oil, Gas, Power & Utilities
    "ADANIENSOL.NS", "ADANIENT.NS", "ADANIGREEN.NS", "ADANIPORTS.NS", "ADANIPOWER.NS",
    "BPCL.NS", "COALINDIA.NS", "GAIL.NS", "HINDPETRO.NS", "IOC.NS",
    "JSWENERGY.NS", "NHPC.NS", "NTPC.NS", "ONGC.NS", "POWERGRID.NS",
    "RELIANCE.NS", "TATAPOWER.NS",

    # Automobiles & Auto Components
    "BAJAJ-AUTO.NS", "BHARATFORG.NS", "BOSCHLTD.NS", "EICHERMOT.NS", "HEROMOTOCO.NS",
    "M&M.NS", "MARUTI.NS", "MOTHERSON.NS", "TMCV.NS", "TVSMOTOR.NS",

    # Consumer Goods, Retail & Hospitality
    "ASIANPAINT.NS", "BRITANNIA.NS", "COLPAL.NS", "DABUR.NS", "DLF.NS",
    "DMART.NS", "ETERNAL.NS", "GODREJCP.NS", "HINDUNILVR.NS", "INDHOTEL.NS",
    "INDIGO.NS", "INDUSTOWER.NS", "ITC.NS", "LODHA.NS", "NESTLEIND.NS",
    "PAGEIND.NS", "PATANJALI.NS", "PIDILITIND.NS", "TATACONSUM.NS", "TITAN.NS",
    "TRENT.NS", "UNITDSPR.NS", "VBL.NS",

    # Industrials, Engineering & Defense
    "ABB.NS", "ACC.NS", "AMBUJACEM.NS", "BEL.NS", "GRASIM.NS",
    "HAL.NS", "HAVELLS.NS", "LT.NS", "MAZDOCK.NS", "SIEMENS.NS",
    "SOLARINDS.NS", "SRF.NS", "ULTRACEMCO.NS",

    # Metals & Mining
    "HINDALCO.NS", "HINDZINC.NS", "JINDALSTEL.NS", "JSWSTEEL.NS", "NMDC.NS",
    "TATASTEEL.NS", "VEDL.NS",

    # Healthcare & Pharmaceuticals
    "APOLLOHOSP.NS", "CIPLA.NS", "DIVISLAB.NS", "DRREDDY.NS", "MANKIND.NS",
    "MAXHEALTH.NS", "SUNPHARMA.NS", "TORNTPHARM.NS", "ZYDUSLIFE.NS",

    # Telecom
    "BHARTIARTL.NS", "IDEA.NS"
]

def get_tickers():
    return TOP_INDIAN_TICKERS