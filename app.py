# app.py — FastAPI NIFTY50 PEMA scanner (125m + Daily) ready for Render
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import yfinance as yf
from typing import Dict, Any

app = FastAPI(title="NIFTY50 PEMA Scanner (125m & Daily)")
application = app

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"status":"ok","docs":"/docs","health":"/health","scan":"/scan?only_signals=true"}

@app.get("/health")
def health():
    return {"status":"ok"}

TICKERS = [
  "RELIANCE.NS","HDFCBANK.NS","ICICIBANK.NS","INFY.NS","TCS.NS",
  "LT.NS","ITC.NS","SBIN.NS","BHARTIARTL.NS","ASIANPAINT.NS",
  "AXISBANK.NS","KOTAKBANK.NS","BAJFINANCE.NS","HINDUNILVR.NS","HCLTECH.NS",
  "MARUTI.NS","WIPRO.NS","NTPC.NS","ULTRACEMCO.NS","POWERGRID.NS",
  "TITAN.NS","ONGC.NS","ADANIENT.NS","ADANIPORTS.NS","COALINDIA.NS",
  "BPCL.NS","BRITANNIA.NS","CIPLA.NS","DRREDDY.NS","EICHERMOT.NS",
  "GRASIM.NS","HDFCLIFE.NS","HEROMOTOCO.NS","HINDALCO.NS","JSWSTEEL.NS",
  "M_M.NS","BAJAJFINSV.NS","BAJAJ-AUTO.NS","DIVISLAB.NS","TATACONSUM.NS",
  "TATAMOTORS.NS","TATASTEEL.NS","TECHM.NS","UPL.NS","SUNPHARMA.NS",
  "APOLLOHOSP.NS","SHREECEM.NS","INDUSINDBK.NS","LTIM.NS","SBILIFE.NS"
]

def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False).mean()

def compute_signals(df: pd.DataFrame, ma_for_sr=21, atr_len=14, atr_mult=0.1) -> dict:
    if df is None or df.empty or len(df) < 50:
        return {"ok": False, "reason": "insufficient_data"}
    hlc3 = (df["High"] + df["Low"] + df["Close"]) / 3
    p8, p13, p21 = ema(hlc3, 8), ema(hlc3, 13), ema(hlc3, 21)
    tr = pd.concat([
        (df["High"] - df["Low"]).abs(),
        (df["High"] - df["Close"].shift()).abs(),
        (df["Low"] - df["Close"].shift()).abs()
    ], axis=1).max(axis=1)
    atr = tr.ewm(span=atr_len, adjust=False).mean()

    c, h, l, o = df.iloc[-1][["Close","High","Low","Open"]]
    pp8, pp13, pp21 = p8.iloc[-2], p13.iloc[-2], p21.iloc[-2]
    p8v, p13v, p21v = p8.iloc[-1], p13.iloc[-1], p21.iloc[-1]
    prev_c = df["Close"].iloc[-2]

    bull = p8v > p13v > p21v
    bear = p8v < p13v < p21v
    x813 = (pp8 <= pp13) and (p8v > p13v)
    x821 = (pp8 <= pp21) and (p8v > p21v)
    x1321= (pp13 <= pp21) and (p13v > p21v)
    px_up_21 = (prev_c <= pp21) and (c > p21v)
    px_dn_21 = (prev_c >= pp21) and (c < p21v)

    tol = atr.iloc[-1] * atr_mult
    maval = {8: p8v, 13: p13v, 21: p21v}.get(ma_for_sr, p21v)
    near_below = (maval - l) <= tol and l <= maval
    near_above = (h - maval) <= tol and h >= maval
    bounce = near_below and c > maval and c > o
    reject = near_above and c < maval and c < o

    return dict(
        ok=True, close=float(c),
        pema8=float(p8v), pema13=float(p13v), pema21=float(p21v),
        bull_stack=bull, bear_stack=bear,
        cross_8_over_13=x813, cross_8_over_21=x821, cross_13_over_21=x1321,
        px_up_21=px_up_21, px_dn_21=px_dn_21,
        bounce=bounce, reject=reject,
        strong_bounce=bounce and bull, strong_reject=reject and bear
    )

def yf_df(ticker: str, period: str, interval: str) -> pd.DataFrame:
    if interval == "125m":
        raw = yf.download(ticker, period="5d", interval="5m", progress=False)
        if raw is None or raw.empty:
            return pd.DataFrame()
        df = raw.rename(columns=str.title)
        df = df.resample("125min").agg({
            "Open":"first","High":"max","Low":"min","Close":"last","Volume":"sum"
        }).dropna()
        return df
    df = yf.download(ticker, period=period, interval=interval, progress=False)
    if df is None or df.empty:
        return pd.DataFrame()
    return df.rename(columns=str.title)

@app.get("/scan")
def scan(ma_for_sr: int = Query(21, ge=8, le=21), only_signals: bool = False):
    out = {"125m": [], "1d": []}
    for tf, period in [("125m","5d"),("1d","3mo")]:
        for sym in TICKERS:
            try:
                df = yf_df(sym, period=period, interval=tf)
                sig = compute_signals(df, ma_for_sr=ma_for_sr)
                if sig.get("ok"):
                    any_sig = any(sig[k] for k in [
                        "cross_8_over_13","cross_8_over_21","cross_13_over_21",
                        "px_up_21","px_dn_21","bounce","reject","strong_bounce","strong_reject"
                    ])
                    if not only_signals or any_sig:
                        out[tf].append({"symbol": sym, **sig})
            except Exception as e:
                out[tf].append({"symbol": sym, "ok": False, "error": str(e)})
    return {"timeframes": out}
