"""The Ratchet - aggressive options (paper only, $1,000, AUD).

Single-market strategies, each as buy & hold and as trend (hold while above the
10-month average, else bonds), with and without the Ratchet vault.
QQQ = Nasdaq 100, QLD = 2x Nasdaq, TQQQ = 3x Nasdaq, BTC-USD = Bitcoin.
Leveraged funds reset daily and can lose most of their value in a crash.
Writes reports/ratchet/aggressive.md.
"""
import os
import pandas as pd
import yfinance as yf

COST = 0.001
START = 1000.0
T = ["QQQ", "QLD", "TQQQ", "BTC-USD", "SPY", "STW.AX", "IEF", "AUDUSD=X"]
raw = yf.download(T, start="2009-01-01", auto_adjust=True, progress=False)["Close"].ffill()
fx = raw["AUDUSD=X"]
aud = pd.DataFrame({k: raw[k] / fx for k in ["QQQ", "QLD", "TQQQ", "BTC-USD", "SPY"]})
aud["STW.AX"] = raw["STW.AX"]
m = aud.resample("ME").last()
bonds = raw["IEF"].resample("ME").last().pct_change()
ret = m.pct_change()
ma = m.rolling(10).mean()


def sim(asset, start, trend, ratchet, vault_r):
    idx = ret.loc[start:].index
    sig = (m[asset] > ma[asset]).astype(float).shift(1).loc[idx] if trend else pd.Series(1.0, index=idx)
    pot, vault, level, prev, hist, dbl = START, 0.0, START, sig.iloc[0], [], 0
    for d in idx:
        s = sig.loc[d]
        if s != prev:
            pot *= 1 - COST
        pot *= 1 + (ret.loc[d, asset] if s else bonds.loc[d])
        vault *= 1 + vault_r.loc[d]
        prev = s
        if ratchet and pot >= 2 * level:
            g = pot - level; vault += g / 2; pot -= g / 2; level = pot; dbl += 1
        hist.append(pot + vault)
    t = pd.Series(hist, index=idx)
    yrs = len(t) / 12
    return t.iloc[-1], vault, dbl, (t.iloc[-1] / START) ** (1 / yrs) - 1, (t / t.cummax() - 1).min()


vault_r = ret[["STW.AX", "SPY"]].mean(axis=1)
names = {"QQQ": "Nasdaq 100", "QLD": "2x Nasdaq", "TQQQ": "3x Nasdaq", "BTC-USD": "Bitcoin"}
blocks = [("2011-01", ["SPY", "QQQ", "QLD", "TQQQ"]), ("2015-08", ["SPY", "QQQ", "BTC-USD"])]
names["SPY"] = "S&P 500 (baseline)"
out = ["# The Ratchet — aggressive options", "",
       "Paper $1,000, AUD, 0.1% switch cost, no tax. Trend = hold while above the 10-month average, else bonds.",
       "Ratchet = half of each doubling locked in a vault (50/50 ASX + US, never traded).", ""]
for start, assets in blocks:
    end = ret.index[-1].strftime("%b %Y")
    first = pd.Timestamp(start).strftime("%b %Y")
    out += [f"## {first} to {end}", "", "| Strategy | End value | Per year | Worst fall | In vault |", "|---|---|---|---|---|"]
    for a in assets:
        for trend, ratchet, label in [(False, False, "buy & hold"), (True, False, "trend"), (True, True, "trend + Ratchet")]:
            if a == "SPY" and trend:
                continue
            f, v, dbl, cagr, dd = sim(a, start, trend, ratchet, vault_r)
            vs = f"${v:,.0f} ({dbl} doublings)" if ratchet else "-"
            out.append(f"| {names[a]} {label} | ${f:,.0f} | {cagr*100:.1f}% | {dd*100:.0f}% | {vs} |")
    out.append("")
os.makedirs("reports/ratchet", exist_ok=True)
open("reports/ratchet/aggressive.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))

# Stress test: simulated 2x / 3x Nasdaq from daily QQQ since 1999 (through the dot-com crash).
q = yf.download("QQQ", start="1999-03-10", auto_adjust=True, progress=False)["Close"].squeeze().pct_change().dropna()
ief = yf.download("IEF", start="2002-07-30", auto_adjust=True, progress=False)["Close"].squeeze().pct_change()
fee = 0.0095 / 252
lines = ["## Stress test: Mar 1999 to now, in USD (simulated from daily Nasdaq 100)", "",
         "Before 2002 the trend switch moves to cash (0%) as bond data starts then.", "",
         "| Strategy | End value | Worst fall | Value at the Oct 2002 bottom |", "|---|---|---|---|"]
for lev in [1, 2, 3]:
    daily = (q * lev - (fee if lev > 1 else 0)).clip(lower=-0.99)
    lvl = (1 + daily).cumprod()
    mth = lvl.resample("ME").last()
    mret = mth.pct_change().fillna(mth.iloc[0] - 1)
    qm = (1 + q).cumprod().resample("ME").last()
    sig = (qm > qm.rolling(10).mean()).astype(float).shift(1).fillna(1)
    safe = ief.resample("ME").apply(lambda x: (1 + x).prod() - 1).reindex(mret.index).fillna(0)
    for trend in [False, True]:
        r = mret * sig + safe * (1 - sig) if trend else mret
        t = START * (1 + r).cumprod()
        bottom = t.loc[:"2002-10-31"].iloc[-1]
        lab = f"{lev}x Nasdaq" if lev > 1 else "Nasdaq 100"
        lines.append(f"| {lab} {'trend' if trend else 'buy & hold'} | ${t.iloc[-1]:,.0f} | {(t / t.cummax() - 1).min()*100:.0f}% | ${bottom:,.0f} |")
open("reports/ratchet/aggressive.md", "a").write("\n" + "\n".join(lines) + "\n")
print("\n".join(lines))
