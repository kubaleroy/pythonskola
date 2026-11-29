#@title VIX lab v2: your exits, clear-MACD fade, "stuck around a level"
import warnings; warnings.filterwarnings("ignore")
import yfinance as yf, pandas as pd, numpy as np
pd.set_option("display.width", 130)

LEV        = 10                # T212 leverage on VIX CFD
TP_PCT     = 9                 # take-profit, % on margin (T212 P/L, spread included)
SL_PCT     = 15                # stop, % on margin
SPREAD_PT  = 0.13              # buy - sell price
PRICE      = 25                # current VIX CFD price
MACD       = (12, 26, 9)       # <- your MACD settings
TICKERS    = ["VX=F", "^VIX", "VIXY"]   # VX=F = VIX futures (24h) if Yahoo has it

SPREAD_BP = SPREAD_PT / PRICE * 1e4
TP_BP = TP_PCT * 100 / LEV + SPREAD_BP     # mid-price move needed to show +TP% (P/L starts at -spread)
SL_BP = SL_PCT * 100 / LEV - SPREAD_BP     # mid-price move that triggers -SL%
BE = SL_PCT / (TP_PCT + SL_PCT) * 100      # win% needed to break even
COIN = SL_BP / (TP_BP + SL_BP) * 100       # win% of random entries (no edge)
rng = np.random.default_rng(1)

def get(t, period, iv):
    try:
        df = yf.download(t, period=period, interval=iv, progress=False, auto_adjust=True, prepost=True)
        s = df["Close"].squeeze().dropna()
        if len(s) < 300: return None
        s.index = s.index.tz_convert("America/New_York")
        return s[~s.index.duplicated()]
    except Exception as e:
        print(t, iv, "failed:", e); return None

def sessions(idx):  # labels in Prague time
    m = idx.hour * 60 + idx.minute
    return np.select([(m >= 180) & (m < 570), (m >= 570) & (m < 975)],
                     ["EU 09:00-15:30", "US 15:30-22:15"], "night")

def trade(lp, i, d, Hmax):
    """Hold until +TP or -SL (gaps fill at the gapped price), else exit after Hmax bars."""
    p = (lp[i + 1:i + Hmax + 1] - lp[i]) * d * 1e4
    if len(p) == 0: return None
    a = np.argmax(p >= TP_BP) if (p >= TP_BP).any() else 10**9
    b = np.argmax(p <= -SL_BP) if (p <= -SL_BP).any() else 10**9
    if a < b: return TP_BP, a + 1, 1.0
    if b < a: return p[b], b + 1, 0.0
    return p[-1], len(p), np.nan

def evaluate(lp, cand, dirn, bm, ndays):
    H30, Hmax = max(1, 30 // bm), 400 // bm            # max hold ~1 trading day
    res, busy = [], -1
    for i in np.where(cand)[0]:
        if i <= busy or i + H30 >= len(lp): continue    # one position at a time
        t = trade(lp, i, dirn[i], Hmax)
        if t is None: continue
        f30 = (lp[i + H30] - lp[i]) * dirn[i] * 1e4
        res.append((t[0] - SPREAD_BP, t[2], f30)); busy = i + t[1]
    if len(res) < 5: return None
    r = np.array(res, dtype=float); w = np.nanmean(r[:, 1]) * 100
    return [len(r), len(r) / ndays, (r[:, 2] > 0).mean() * 100, r[:, 2].mean(),
            w, r[:, 0].mean(), r[:, 0].mean() * LEV / 100, r[:, 0].sum() * LEV / 100]

COLS = ["trades", "per_day", "hit30%", "avg30bp", "win%", "net_bp/trade", "net%margin/trade", "total%margin"]

def macd_parts(s):
    x = pd.Series(s.values); F, S, G = MACD
    md = x.ewm(span=F, adjust=False).mean() - x.ewm(span=S, adjust=False).mean()
    h = md - md.ewm(span=G, adjust=False).mean(); dm = md.diff(); ah = h.abs()
    turn = ((ah < ah.shift()) & (ah.shift() >= ah.shift(2)) & (dm.abs() < dm.abs().shift())
            & (md.abs() > ah) & (np.sign(md) == np.sign(h))).values
    return md, turn

# ---------------------------------------------------------------- T1: MACD fade by how "clear" the stretch is
def t1(s, bm, mask=None):
    lp = np.log(s.values); ndays = s.index.normalize().nunique()
    md, turn = macd_parts(s); dirn = -np.sign(md.values)
    z = (md / md.rolling(400 // bm, min_periods=50).std()).abs().values   # blue line vs its ~1-day spread
    m = np.ones(len(lp), bool) if mask is None else mask
    rows = {}
    rnd = evaluate(lp, m & (rng.random(len(lp)) < 0.05), rng.choice([-1.0, 1.0], len(lp)), bm, ndays)
    if rnd: rows["RANDOM entry+dir"] = rnd
    for zt in [0, 1.5, 2, 2.5]:
        r = evaluate(lp, turn & (z >= zt) & m, dirn, bm, ndays)
        b = evaluate(lp, (z >= zt) & m, dirn, bm, ndays)
        if r: rows[f"MACD z>={zt}"] = r
        if b: rows[f"  no-trigger z>={zt}"] = b
    return pd.DataFrame(rows, index=COLS).T

# ---------------------------------------------------------------- T2: fade stretches from 60-min mean
def t2(s, bm, mask=None):
    lp = np.log(s.values); ndays = s.index.normalize().nunique()
    W = max(6, 60 // bm); x = pd.Series(lp)
    zp = ((x - x.rolling(W).mean()) / x.rolling(W).std()).values
    m = np.ones(len(lp), bool) if mask is None else mask; rows = {}
    for zt in [1.5, 2, 2.5, 3]:
        prev = np.abs(np.r_[0, zp[:-1]])
        cross = (np.abs(zp) >= zt) & (prev < zt) & m
        r = evaluate(lp, cross, -np.sign(zp), bm, ndays)
        if r: rows[f"fade |z|>={zt}"] = r
    return pd.DataFrame(rows, index=COLS).T

# ---------------------------------------------------------------- T3: mean-reverting? (variance ratio) + noise vs spread
def t3(s, bm):
    lp = np.log(s.values); tm = s.index.asi8 // 60_000_000_000; ses = sessions(s.index)
    r1 = np.diff(lp); g1 = np.diff(tm) <= bm; out = {}
    for sn in np.unique(ses):
        row = {}
        for q in [5, 15, 60]:
            Q = q // bm
            if Q < 2: continue
            i = np.arange(len(lp) - Q); good = (tm[i + Q] - tm[i] <= Q * bm + bm) & (ses[i] == sn)
            rq = (lp[i + Q] - lp[i])[good]; base = r1[g1 & (ses[:-1] == sn)]
            if len(rq) > 50 and len(base) > 50: row[f"VR{q}m"] = rq.var() / (Q * base.var())
        W = max(2, 15 // bm)
        rg = ((pd.Series(lp).rolling(W).max() - pd.Series(lp).rolling(W).min()) * 1e4).values[ses == sn]
        row["med15m_range_bp"] = np.nanmedian(rg); row["bars"] = (ses == sn).sum(); out[sn] = row
    return pd.DataFrame(out).T

# ---------------------------------------------------------------- run
print(f"LEV {LEV}x | spread {SPREAD_BP:.0f}bp = -{SPREAD_BP*LEV/100:.1f}% of margin the moment you open")
print(f"TP +{TP_PCT}% needs VIX to move {TP_BP:.0f}bp ({TP_BP*PRICE/1e4:.2f}pt) your way; SL -{SL_PCT}% hits after {SL_BP:.0f}bp ({SL_BP*PRICE/1e4:.2f}pt) against")
print(f"Break-even win% = {BE:.1f}%   Random entries win ~{COIN:.1f}%")
print("RANDOM row = random entries + random direction, same exits. Anything must beat it AND have net > 0.")
print("no-trigger = same MACD stretch without 'bar turns white'. VR<1 = mean-reverting, >1 = trending.")
for tk in TICKERS:
    for period, iv, bm in [("7d", "1m", 1), ("60d", "5m", 5)]:
        s = get(tk, period, iv)
        if s is None: print(f"\n{tk} {iv}: no data"); continue
        print(f"\n================ {tk} {iv}: {s.index[0]:%m-%d} -> {s.index[-1]:%m-%d}, {len(s)} bars")
        print("-- T3 mean reversion / noise by session"); print(t3(s, bm).round(2).to_string())
        print("-- T1 MACD fade with your exits"); print(t1(s, bm).round(1).to_string())
        print("-- T2 fade stretch from 60m mean, your exits"); print(t2(s, bm).round(1).to_string())
        ses = sessions(s.index)
        if iv == "5m" and (ses != "US 15:30-22:15").mean() > 0.2:
            for sn in ["EU 09:00-15:30", "US 15:30-22:15", "night"]:
                a = t1(s, bm, ses == sn); b = t2(s, bm, ses == sn)
                keep = [i for i in a.index if i in ("RANDOM entry+dir", "MACD z>=1.5", "MACD z>=2")]
                print(f"-- {sn} only"); print(pd.concat([a.loc[keep], b]).round(1).to_string())