#!/usr/bin/env python3
"""Genera data/data.json con ratings estadísticos, calendario, cuotas y resultados.
Fuente única, gratuita y sin clave ni límite de créditos: football-data.co.uk (resultados con tiros, córners y tarjetas,
más cuotas de varias casas y calendario con cuotas). Solo usa la librería estándar de Python."""
import os, sys, json, csv, io, math, time, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

BASE = "https://www.football-data.co.uk"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "data.json")
# Todas las divisiones con calendario y cuotas en football-data.co.uk. Las que publique la web y no estén aquí se añaden solas.
LEAGUE_INFO = {  # código: (nombre, país)
    "SP1": ("LaLiga", "España"), "SP2": ("LaLiga 2", "España"),
    "E0": ("Premier League", "Inglaterra"), "E1": ("Championship", "Inglaterra"), "E2": ("League One", "Inglaterra"),
    "E3": ("League Two", "Inglaterra"), "EC": ("National League", "Inglaterra"),
    "SC0": ("Premiership (Escocia)", "Escocia"), "SC1": ("Championship (Escocia)", "Escocia"),
    "SC2": ("League One (Escocia)", "Escocia"), "SC3": ("League Two (Escocia)", "Escocia"),
    "D1": ("Bundesliga", "Alemania"), "D2": ("2. Bundesliga", "Alemania"),
    "I1": ("Serie A", "Italia"), "I2": ("Serie B", "Italia"),
    "F1": ("Ligue 1", "Francia"), "F2": ("Ligue 2", "Francia"),
    "N1": ("Eredivisie", "Países Bajos"), "B1": ("Pro League (Bélgica)", "Bélgica"), "P1": ("Primeira Liga", "Portugal"),
    "T1": ("Süper Lig", "Turquía"), "G1": ("Super League (Grecia)", "Grecia"),
}
TOP_DIVISIONS = {"SP1", "E0", "D1", "I1", "F1", "N1", "B1", "P1", "T1", "G1", "SC0"}
HALF_LIFE = 110      # días: un partido pierde la mitad de peso cada 110 días
K_PRIOR = 4.0        # "partidos ficticios" de regularización hacia la media de la liga
SHOT_W = 0.35        # peso de los tiros a puerta (proxy de xG) frente a los goles reales
BT_N = 40            # partidos usados en la validación fuera de muestra
DAYS_AHEAD = 10
LONDON = ZoneInfo("Europe/London")

def http_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pronosticador personal)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8-sig", errors="replace")

def season_codes(now):
    y = now.year if now.month >= 7 else now.year - 1
    return f"{y % 100:02d}{(y + 1) % 100:02d}", f"{(y - 1) % 100:02d}{y % 100:02d}"

def num(x):
    try:
        v = float(str(x).strip())
        return v if math.isfinite(v) else None
    except Exception:
        return None

def col(r, *names):
    for n in names:
        v = num(r.get(n))
        if v is not None: return v
    return None

def parse_dt(d, t):
    d = (d or "").strip()
    for f in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            dd = datetime.strptime(d, f); break
        except ValueError:
            dd = None
    if dd is None: return None
    try:
        hh, mm = (t or "12:00").strip().split(":")[:2]; dd = dd.replace(hour=int(hh), minute=int(mm))
    except Exception:
        dd = dd.replace(hour=12)
    return dd.replace(tzinfo=LONDON).astimezone(timezone.utc)

def oe(r, sharp, avg, best, b365):
    d = {}
    for k, names in (("s", sharp), ("a", avg), ("b", best), ("c", b365)):
        v = col(r, *names)
        if v and v > 1: d[k] = round(v, 3)
    return d or None

def parse_odds(r):
    o = {"1": oe(r, ("PSH", "PH"), ("AvgH", "BbAvH"), ("MaxH", "BbMxH"), ("B365H",)),
         "X": oe(r, ("PSD", "PD"), ("AvgD", "BbAvD"), ("MaxD", "BbMxD"), ("B365D",)),
         "2": oe(r, ("PSA", "PA"), ("AvgA", "BbAvA"), ("MaxA", "BbMxA"), ("B365A",)),
         "O": oe(r, ("P>2.5",), ("Avg>2.5", "BbAv>2.5"), ("Max>2.5", "BbMx>2.5"), ("B365>2.5",)),
         "U": oe(r, ("P<2.5",), ("Avg<2.5", "BbAv<2.5"), ("Max<2.5", "BbMx<2.5"), ("B365<2.5",))}
    line = col(r, "AHh", "BbAHh")
    if line is not None:
        h = oe(r, ("PAHH",), ("AvgAHH", "BbAvAHH"), ("MaxAHH", "BbMxAHH"), ("B365AHH",))
        a = oe(r, ("PAHA",), ("AvgAHA", "BbAvAHA"), ("MaxAHA", "BbMxAHA"), ("B365AHA",))
        if h and a: o["ah"] = {"l": line, "H": h, "A": a}
    return {k: v for k, v in o.items() if v}

def parse_matches(text, fixtures=False):
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        h, a = (r.get("HomeTeam") or "").strip(), (r.get("AwayTeam") or "").strip()
        d = parse_dt(r.get("Date"), r.get("Time"))
        if not (h and a and d): continue
        m = {"div": (r.get("Div") or "").strip(), "date": d, "home": h, "away": a, "odds": parse_odds(r)}
        if not fixtures:
            hg, ag = num(r.get("FTHG")), num(r.get("FTAG"))
            if hg is None or ag is None: continue
            m.update(hg=int(hg), ag=int(ag), hh=col(r, "HTHG"), ha=col(r, "HTAG"), hs=col(r, "HS"), as_=col(r, "AS"),
                     hst=col(r, "HST"), ast=col(r, "AST"), hc=col(r, "HC"), ac=col(r, "AC"), hy=col(r, "HY"), ay=col(r, "AY"))
            cl = {"1": col(r, "PSCH", "AvgCH"), "X": col(r, "PSCD", "AvgCD"), "2": col(r, "PSCA", "AvgCA"),
                  "O": col(r, "PC>2.5", "AvgC>2.5"), "U": col(r, "PC<2.5", "AvgC<2.5")}
            m["close"] = {k: round(v, 3) for k, v in cl.items() if v and v > 1}
        out.append(m)
    return out

def tau(i, j, lh, la, rho):
    if i == 0 and j == 0: return 1 - lh * la * rho
    if i == 0 and j == 1: return 1 + lh * rho
    if i == 1 and j == 0: return 1 + la * rho
    if i == 1 and j == 1: return 1 - rho
    return 1.0

def pois(mu, n):
    r = [math.exp(-mu)]
    for k in range(1, n + 1): r.append(r[-1] * mu / k)
    return r

def score_matrix(lh, la, rho, n=10):
    ph, pa = pois(lh, n), pois(la, n)
    P = [[ph[i] * pa[j] * tau(i, j, lh, la, rho) for j in range(n + 1)] for i in range(n + 1)]
    s = sum(map(sum, P))
    return [[x / s for x in row] for row in P]

def probs(lh, la, rho):
    P = score_matrix(lh, la, rho)
    p1 = sum(P[i][j] for i in range(11) for j in range(11) if i > j)
    px = sum(P[i][i] for i in range(11))
    po = sum(P[i][j] for i in range(11) for j in range(11) if i + j > 2)
    return p1, px, 1 - p1 - px, po

def fit_rates(ms, ref, fh, fa, hl=HALF_LIFE, K=K_PRIOR, iters=30):
    rows = []
    for m in ms:
        if m["date"] >= ref or m.get(fh) is None or m.get(fa) is None: continue
        age = (ref - m["date"]).total_seconds() / 86400
        rows.append((m["home"], m["away"], m[fh], m[fa], 0.5 ** (age / hl)))
    if len(rows) < 20: return None
    teams = sorted({t for r in rows for t in r[:2]})
    att = {t: 1.0 for t in teams}; de = dict(att)
    sw = sum(r[4] for r in rows)
    m0 = sum(r[4] * (r[2] + r[3]) for r in rows) / sw / 2
    mu, hfa = max(m0 * 0.9, 0.05), 1.25
    for _ in range(iters):
        na = {t: K * m0 for t in teams}; da = dict(na); nd = dict(na); dd = dict(na)
        for h, a, gh, ga, w in rows:
            na[h] += w * gh; da[h] += w * mu * hfa * de[a]
            na[a] += w * ga; da[a] += w * mu * de[h]
            nd[a] += w * gh; dd[a] += w * mu * hfa * att[h]
            nd[h] += w * ga; dd[h] += w * mu * att[a]
        att = {t: na[t] / da[t] for t in teams}; de = {t: nd[t] / dd[t] for t in teams}
        sa, sd = sum(att.values()) / len(att), sum(de.values()) / len(de)
        att = {t: v / sa for t, v in att.items()}; de = {t: v / sd for t, v in de.items()}
        sh = sum(w * gh for h, a, gh, ga, w in rows); sg = sum(w * ga for h, a, gh, ga, w in rows)
        eh = sum(w * att[h] * de[a] for h, a, gh, ga, w in rows); eg = sum(w * att[a] * de[h] for h, a, gh, ga, w in rows)
        mu = sg / eg; hfa = (sh / eh) / mu
    num_, den_ = 0.0, 0.0
    for h, a, gh, ga, w in rows:
        for x, l in ((gh, mu * hfa * att[h] * de[a]), (ga, mu * att[a] * de[h])):
            num_ += w * (x - l) ** 2; den_ += w * l
    return {"mu": mu, "hfa": hfa, "att": att, "def": de, "phi": max(1.0, num_ / den_), "rows": rows}

def fit_rho(f):
    best, bl = 0.0, -1e18
    for k in range(-12, 3):
        rho = k * 0.02; ll = 0.0
        for h, a, gh, ga, w in f["rows"]:
            if gh > 1 or ga > 1: continue
            lh = f["mu"] * f["hfa"] * f["att"][h] * f["def"][a]; la = f["mu"] * f["att"][a] * f["def"][h]
            t = tau(int(round(gh)), int(round(ga)), lh, la, rho)
            if t <= 0: ll = -1e18; break
            ll += w * math.log(t)
        if ll > bl: best, bl = rho, ll
    return round(best, 3)

def add_effective_goals(ms):
    g = sum(m["hg"] + m["ag"] for m in ms if m.get("hst") is not None and m.get("ast") is not None)
    s = sum(m["hst"] + m["ast"] for m in ms if m.get("hst") is not None and m.get("ast") is not None)
    c = g / s if s > 0 else None
    for m in ms:
        if c and m.get("hst") is not None and m.get("ast") is not None:
            m["gh"] = (1 - SHOT_W) * m["hg"] + SHOT_W * m["hst"] * c
            m["ga"] = (1 - SHOT_W) * m["ag"] + SHOT_W * m["ast"] * c
        else:
            m["gh"], m["ga"] = float(m["hg"]), float(m["ag"])

def devig(o, keys):
    v = []
    for k in keys:
        e = o.get(k)
        x = (e or {}).get("s") or (e or {}).get("a")
        if not x: return None
        v.append(1 / x)
    s = sum(v)
    return [x / s for x in v]

def backtest(allm, cur, n=BT_N):
    cand = sorted([m for m in cur if devig(m["odds"], ["1", "X", "2"])], key=lambda m: m["date"])[-n:]
    rec = []
    for m in cand:
        train = [x for x in allm if x["date"] < m["date"]]
        f = fit_rates(train, m["date"], "gh", "ga", iters=12)
        if not f or m["home"] not in f["att"] or m["away"] not in f["att"]: continue
        rho = -0.05
        lh = f["mu"] * f["hfa"] * f["att"][m["home"]] * f["def"][m["away"]]; la = f["mu"] * f["att"][m["away"]] * f["def"][m["home"]]
        p1, px, p2, po = probs(lh, la, rho)
        k3 = devig(m["odds"], ["1", "X", "2"]); k2 = devig(m["odds"], ["O", "U"])
        idx = 0 if m["hg"] > m["ag"] else 1 if m["hg"] == m["ag"] else 2
        rec.append(((p1, px, p2), k3, idx, po, k2[0] if k2 else None, m["hg"] + m["ag"] > 2, m["odds"]))
    if not rec: return {"n": 0, "w1": 0.6, "w2": 0.6}
    def best(o, k):
        e = o.get(k) or {}
        return e.get("b") or e.get("a") or e.get("s")
    ws = [i / 10 for i in range(11)]
    def ll(w):
        t = 0.0
        for pm, pk, idx, *_ in rec: t -= math.log(max(1e-9, (1 - w) * pm[idx] + w * pk[idx]))
        return t / len(rec)
    L = [ll(w) for w in ws]
    w1 = ws[min(range(11), key=lambda i: L[i])] if len(rec) >= 20 else 0.6
    r2 = [r for r in rec if r[4] is not None]
    w2 = 0.6
    if len(r2) >= 20:
        def ll2(w):
            t = 0.0
            for _, _, _, po, pk, over, _o in r2:
                p = (1 - w) * po + w * pk; t -= math.log(max(1e-9, p if over else 1 - p))
            return t / len(r2)
        L2 = [ll2(w) for w in ws]; w2 = ws[min(range(11), key=lambda i: L2[i])]
    clip = lambda x: round(min(0.9, max(0.2, x)), 2)
    wf = clip(w1); stake = prof = 0.0
    for pm, pk, idx, _po, _k2, _ov, o in rec:   # simulación: apostar 1 u. a cada resultado 1X2 con valor > 5 % a la mejor cuota
        for i, key in enumerate(("1", "X", "2")):
            q = best(o, key); p = (1 - wf) * pm[i] + wf * pk[i]
            if q and p * q - 1 > 0.05:
                stake += 1; prof += (q - 1) if idx == i else -1
    return {"n": len(rec), "w1": wf, "w2": clip(w2), "m": round(L[0], 4), "k": round(L[10], 4), "b": round(min(L), 4),
            "nb": int(stake), "roi": round(prof / stake, 3) if stake else None}

def standings(cur):
    T = {}; hist = {}; HO = {}; AW = {}
    for m in cur:
        for t, gf, gc, side in ((m["home"], m["hg"], m["ag"], HO), (m["away"], m["ag"], m["hg"], AW)):
            res = "G" if gf > gc else "E" if gf == gc else "P"
            for D in (T, side):
                r = D.setdefault(t, [0, 0, 0, 0, 0, 0]); r[0] += 1; r[4] += gf; r[5] += gc; r[{"G": 1, "E": 2, "P": 3}[res]] += 1
            hist.setdefault(t, []).append((m["date"], res))
    forms = {t: "".join(x[1] for x in sorted(h)[-5:]) for t, h in hist.items()}
    last = {t: max(x[0] for x in h).strftime("%Y-%m-%dT%H:%MZ") for t, h in hist.items()}
    return T, forms, last, HO, AW

def build_league(code, name, cur, prev, fx, now):
    allm = sorted(prev + cur, key=lambda m: m["date"])
    if len(allm) < 40 or not fx and not cur: return None
    add_effective_goals(allm)
    f = fit_rates(allm, now + timedelta(seconds=1), "gh", "ga")
    if not f: return None
    rho = fit_rho(f)
    fc = fit_rates(allm, now + timedelta(seconds=1), "hc", "ac")
    fy = fit_rates(allm, now + timedelta(seconds=1), "hy", "ay")
    tot = sum((m["hg"] + m["ag"]) for m in allm if m.get("hh") is not None and m.get("ha") is not None)
    h1 = sum((m["hh"] + m["ha"]) for m in allm if m.get("hh") is not None and m.get("ha") is not None)
    P = {"mu": round(f["mu"], 4), "hfa": round(f["hfa"], 4), "rho": rho, "r1": round(h1 / tot, 3) if tot else 0.44}
    if fc: P["c"] = {"mu": round(fc["mu"], 3), "hfa": round(fc["hfa"], 3), "phi": round(fc["phi"], 3)}
    if fy: P["y"] = {"mu": round(fy["mu"], 3), "hfa": round(fy["hfa"], 3), "phi": round(fy["phi"], 3)}
    bt = backtest(allm, cur); P["w1"], P["w2"] = bt["w1"], bt["w2"]; P["bt"] = {k: v for k, v in bt.items() if k in ("n", "m", "k", "b", "nb", "roi")}
    T, forms, last, HO, AW = standings(cur)
    names = set(T) | {x["home"] for x in fx} | {x["away"] for x in fx}
    teams = {}
    for t in sorted(names):
        d = {"r": T.get(t, [0] * 6), "ho": HO.get(t, [0] * 6), "aw": AW.get(t, [0] * 6), "lm": last.get(t), "f": forms.get(t, ""), "a": round(f["att"].get(t, 1.0), 4), "d": round(f["def"].get(t, 1.0), 4)}
        if fc: d["ca"], d["cd"] = round(fc["att"].get(t, 1.0), 4), round(fc["def"].get(t, 1.0), 4)
        if fy: d["ya"], d["yd"] = round(fy["att"].get(t, 1.0), 4), round(fy["def"].get(t, 1.0), 4)
        teams[t] = d
    def h2h(x):
        ms = sorted([m for m in allm if {m["home"], m["away"]} == {x["home"], x["away"]}], key=lambda m: m["date"], reverse=True)[:3]
        return [{"d": m["date"].strftime("%Y-%m-%d"), "h": m["home"], "a": m["away"], "s": f"{m['hg']}-{m['ag']}"} for m in ms]
    fxo = [{"date": x["date"].strftime("%Y-%m-%dT%H:%MZ"), "home": x["home"], "away": x["away"], "odds": x["odds"], "h2h": h2h(x)} for x in fx]
    cut = now - timedelta(days=16)
    res = [{"date": m["date"].strftime("%Y-%m-%dT%H:%MZ"), "home": m["home"], "away": m["away"], "hg": m["hg"], "ag": m["ag"],
            "hh": m.get("hh"), "ha": m.get("ha"), "hc": m.get("hc"), "ac": m.get("ac"), "hy": m.get("hy"), "ay": m.get("ay"), "c": m.get("close") or None}
           for m in cur if m["date"] >= cut]
    return {"code": code, "name": name, "p": P, "teams": teams, "fixtures": fxo, "results": res, "_cur": cur}

def devig_list(o, keys):
    return devig(o, keys)

def log_predictions(L, log, now):
    """Registra una sola vez, antes de cada partido, lo que la app predice y a qué cuotas (para medir el acierto real sin trampa)."""
    P = L["p"]; known = {e["k"] for e in log}
    for f in L["fixtures"]:
        k = f"{L['code']}|{f['home']}|{f['away']}|{f['date'][:10]}"
        H, A = L["teams"].get(f["home"]), L["teams"].get(f["away"])
        if k in known or not H or not A or datetime.strptime(f["date"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc) < now: continue
        lh = P["mu"] * P["hfa"] * H["a"] * A["d"]; la = P["mu"] * A["a"] * H["d"]
        p1, px, p2, po = probs(lh, la, P["rho"]); o = f["odds"]
        k3, k2 = devig(o, ["1", "X", "2"]), devig(o, ["O", "U"])
        w1, w2 = P["w1"], P["w2"]
        bp = [(1 - w1) * a + w1 * b for a, b in zip((p1, px, p2), k3)] if k3 else None
        bo = (1 - w2) * po + w2 * k2[0] if k2 else None
        best = {}
        for key in ("1", "X", "2", "O", "U"):
            e = o.get(key) or {}
            v = e.get("b") or e.get("a") or e.get("s")
            if v: best[key] = v
        log.append({"k": k, "lg": L["name"], "d": f["date"], "h": f["home"], "a": f["away"], "p": [round(x, 4) for x in (p1, px, p2)], "po": round(po, 4),
                    "kp": [round(x, 4) for x in k3] if k3 else None, "ko": round(k2[0], 4) if k2 else None,
                    "bp": [round(x, 4) for x in bp] if bp else None, "bo": round(bo, 4) if bo is not None else None, "od": best, "r": None, "ov": None})

def grade_log(log, curs):
    for e in log:
        if e["r"] is not None: continue
        d0 = datetime.strptime(e["d"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
        for m in curs.get(e["lg"], []):
            if m["home"] == e["h"] and m["away"] == e["a"] and abs((m["date"] - d0).total_seconds()) < 3 * 86400:
                e["r"] = 0 if m["hg"] > m["ag"] else 1 if m["hg"] == m["ag"] else 2; e["ov"] = 1 if m["hg"] + m["ag"] > 2 else 0; break

def track_summary(log):
    g = [e for e in log if e["r"] is not None]
    out = {"n": len(log), "g": len(g)}
    if not g: return out
    ll = lambda ps: -sum(math.log(max(1e-9, p)) for p in ps) / len(ps)
    out["m"] = round(ll([e["p"][e["r"]] for e in g]), 4)
    gk = [e for e in g if e["kp"]]; gb = [e for e in g if e["bp"]]
    if gk: out["k"] = round(ll([e["kp"][e["r"]] for e in gk]), 4); out["mk"] = round(ll([e["p"][e["r"]] for e in gk]), 4)
    if gb: out["b"] = round(ll([e["bp"][e["r"]] for e in gb]), 4); out["mb"] = round(ll([e["p"][e["r"]] for e in gb]), 4)
    bins = [[0, 0, 0] for _ in range(10)]
    for e in gb:
        for i in range(3):
            b = min(9, int(e["bp"][i] * 10)); bins[b][0] += 1; bins[b][1] += e["bp"][i]; bins[b][2] += 1 if e["r"] == i else 0
    out["bins"] = [[n, round(sp / n, 3), round(w / n, 3)] if n else [0, 0, 0] for n, sp, w in bins]
    stake = prof = 0.0
    for e in gb:
        for i, key in enumerate(("1", "X", "2")):
            q = e["od"].get(key)
            if q and e["bp"][i] * q - 1 > 0.05: stake += 1; prof += (q - 1) if e["r"] == i else -1
        if e["bo"] is not None:
            for key, p, win in (("O", e["bo"], e["ov"] == 1), ("U", 1 - e["bo"], e["ov"] == 0)):
                q = e["od"].get(key)
                if q and p * q - 1 > 0.05: stake += 1; prof += (q - 1) if win else -1
    out["nb"] = int(stake); out["roi"] = round(prof / stake, 3) if stake else None
    return out

def main():
    now = datetime.now(timezone.utc)
    cur_s, prev_s = season_codes(now)
    errors = []
    fxall = []
    try:
        fxall = parse_matches(http_text(f"{BASE}/fixtures.csv"), fixtures=True)
    except Exception as e:
        errors.append(f"fixtures.csv: {e}")
    lim = now + timedelta(days=DAYS_AHEAD)
    leagues = []
    found = {x["div"] for x in fxall}
    divs = [d for d in LEAGUE_INFO if d in found] + sorted(found - set(LEAGUE_INFO)) if found else list(LEAGUE_INFO)
    for code in divs:
        name, country = LEAGUE_INFO.get(code, (code, "Otros"))
        try:
            cur = parse_matches(http_text(f"{BASE}/mmz4281/{cur_s}/{code}.csv"))
            try: prev = parse_matches(http_text(f"{BASE}/mmz4281/{prev_s}/{code}.csv"))
            except Exception: prev = []
            fx = [x for x in fxall if x["div"] == code and now - timedelta(hours=3) <= x["date"] <= lim]
            L = build_league(code, name, cur, prev, fx, now)
            if L: L["cn"], L["t"] = country, 1 if code in TOP_DIVISIONS else 0; leagues.append(L)
            else: errors.append(f"{name}: datos insuficientes")
        except Exception as e:
            errors.append(f"{name}: {e}")
        time.sleep(1)
    prev = {}
    if os.path.exists(OUT):
        try: prev = json.load(open(OUT, encoding="utf-8"))
        except Exception: prev = {}
    log = prev.get("log", [])
    curs = {L["name"]: L.pop("_cur") for L in leagues}
    for L in leagues: log_predictions(L, log, now)
    grade_log(log, curs)
    cut = (now - timedelta(days=150)).strftime("%Y-%m-%dT%H:%MZ")
    log = [e for e in log if e["d"] >= cut][-3000:]
    if not leagues:
        old = prev or None
        if old: print("Sin datos nuevos; se mantiene data.json anterior. Errores:", errors); return
        sys.exit(f"No se pudo generar ninguna liga: {errors}")
    out = {"updated": now.isoformat(), "errors": errors, "track": track_summary(log), "log": log, "leagues": leagues}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"OK {len(leagues)} ligas, {sum(len(l['fixtures']) for l in leagues)} partidos próximos, avisos: {errors or 'ninguno'}")

if __name__ == "__main__":
    main()
