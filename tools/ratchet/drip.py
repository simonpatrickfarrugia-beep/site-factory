"""IMN drip portfolio: $1.50 a day saved, invested once a month (paper simulation).

Uses the same prices and strategy weights as backtest.py. Each month-end adds
$1.50 x days in that month, less a flat $3 brokerage per monthly buy.
Writes reports/ratchet/drip.md.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import backtest as b  # noqa: E402

DAILY = 1.50
FEE = 3.0
W = b.weights()
pick = ["Buy & hold ASX 200", "Buy & hold 50/50 ASX + US", "Trend: ASX + US + global (1/3 each)"]

rows = []
for name in pick:
    w = W[name]
    pot, paid, prev = 0.0, 0.0, w.iloc[0]
    for d in b.ret.index:
        cur = w.loc[d]
        if cur.sum() == 0:
            cur = (w.columns == "AU").astype(float)
        pot *= 1 - b.COST * (cur - prev).abs().sum() / 2
        pot *= 1 + (cur * b.ret.loc[d]).sum()
        add = DAILY * d.day  # d is month-end, so d.day = days in month
        pot += add - FEE
        paid += add
        prev = cur
    rows.append((name, paid, pot))

first, last = b.ret.index[0].strftime("%b %Y"), b.ret.index[-1].strftime("%b %Y")
out = [f"# IMN drip portfolio: ${DAILY:.2f} a day ({first} to {last})", "",
       f"Saved daily, invested once a month, ${FEE:.0f} brokerage per buy. AUD, paper only, no tax.", "",
       "| Strategy | Put in | Worth now | Gain |", "|---|---|---|---|"]
for name, paid, pot in rows:
    out.append(f"| {name} | ${paid:,.0f} | ${pot:,.0f} | {((pot/paid)-1)*100:+.0f}% |")
os.makedirs("reports/ratchet", exist_ok=True)
open("reports/ratchet/drip.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))
