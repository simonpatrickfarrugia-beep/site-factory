"""The Ratchet - v1 backtest (paper only).

Monthly S&P 500 data since 1871 (Shiller dataset via github.com/datasets/s-and-p-500).
Stocks = S&P 500 total return (price + dividends). Safe asset = 10-year US
government bond proxy built from the long interest rate.
Strategies: buy & hold, trend following, momentum, trailing stop.
Ratchet overlay: each time the trading pot doubles from its level, half the
gain moves to a locked vault (held in the index fund, never traded).
"""
import sys
import pandas as pd
import numpy as np

COST = 0.001  # 0.1% per switch (brokerage + spread)
START = 1000.0

df = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "data/sp500.csv", parse_dates=["Date"])
df = df.set_index("Date")
px = df["SP500"]
div = df["Dividend"].replace(0, np.nan).ffill()
yld = df["Long Interest Rate"].replace(0, np.nan).ffill() / 100

stock_ret = px.pct_change() + (div / 12) / px.shift(1)
# bond proxy: carry + duration * yield change (duration ~7)
bond_ret = yld.shift(1) / 12 - 7 * (yld - yld.shift(1))
rets = pd.DataFrame({"stock": stock_ret, "bond": bond_ret}).dropna()
px = px.loc[rets.index]

ma10 = px.rolling(10).mean()
stock_12 = (1 + rets["stock"]).rolling(12).apply(np.prod, raw=True) - 1
bond_12 = (1 + rets["bond"]).rolling(12).apply(np.prod, raw=True) - 1


def signals():
    """Return dict of strategy -> Series of 1 (stocks) / 0 (bonds), decided at
    the end of the previous month so there's no look-ahead."""
    out = {"Buy & hold": pd.Series(1, index=rets.index)}
    out["Trend (10-month avg)"] = (px > ma10).astype(int).shift(1)
    out["Momentum (12-month)"] = (stock_12 > bond_12).astype(int).shift(1)
    # trailing stop: exit after a 15% fall from peak, re-enter when back above avg
    pos, peak, s = 1, px.iloc[0], []
    for p, m in zip(px, ma10):
        s.append(pos)
        if pos:
            peak = max(peak, p)
            if p < peak * 0.85:
                pos = 0
        elif not np.isnan(m) and p > m:
            pos, peak = 1, p
    out["Trailing stop (15%)"] = pd.Series(s, index=rets.index).shift(1)
    return {k: v.fillna(1) for k, v in out.items()}


def run(sig, start, end, ratchet=False):
    r = rets.loc[start:end]
    sg = sig.loc[start:end]
    pot, vault, level = START, 0.0, START
    prev, hist, doublings = sg.iloc[0], [], []
    for d, row in r.iterrows():
        s = sg.loc[d]
        g = row["stock"] if s else row["bond"]
        if s != prev:
            pot *= 1 - COST
        pot *= 1 + g
        vault *= 1 + row["stock"]
        prev = s
        if ratchet and pot >= 2 * level:
            gain = pot - level
            vault += gain / 2
            pot -= gain / 2
            level = pot
            doublings.append(d)
        hist.append(pot + vault)
    total = pd.Series(hist, index=r.index)
    years = len(r) / 12
    cagr = (total.iloc[-1] / START) ** (1 / years) - 1
    dd = (total / total.cummax() - 1).min()
    switches = int((sg.diff().abs() > 0).sum())
    return dict(final=total.iloc[-1], vault=vault, cagr=cagr, maxdd=dd,
                switches=switches, doublings=doublings, years=years)


def fmt(x):
    return f"${x:,.0f}"


if __name__ == "__main__":
    sigs = signals()
    last = rets.index[-1].strftime("%Y-%m")
    periods = [("1900", last), ("1996", last), ("2006", last)]
    lines = []
    for a, b in periods:
        lines.append(f"\n## {a} to {b} (start {fmt(START)})\n")
        lines.append("| Strategy | End value | Per year | Worst fall | Switches |")
        lines.append("|---|---|---|---|---|")
        for name, sg in sigs.items():
            m = run(sg, a, b)
            lines.append(f"| {name} | {fmt(m['final'])} | {m['cagr']*100:.1f}% | {m['maxdd']*100:.0f}% | {m['switches']} |")
        # ratchet on each active strategy
        lines.append("")
        lines.append("| With the Ratchet | End value | Of which in vault | Doublings | Per year | Worst fall |")
        lines.append("|---|---|---|---|---|---|")
        for name, sg in sigs.items():
            if name == "Buy & hold":
                continue
            m = run(sg, a, b, ratchet=True)
            lines.append(f"| {name} | {fmt(m['final'])} | {fmt(m['vault'])} | {len(m['doublings'])} | {m['cagr']*100:.1f}% | {m['maxdd']*100:.0f}% |")
    print("\n".join(lines))
