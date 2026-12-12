"""Günde bir kez BIST hisse kapanışlarını ve TEFAS fon fiyatlarını alıp prices.json'a yazar.
Uygulama bu dosyayı kendi adresinden okur (tarayıcı engeli olmaz)."""
import json, re, datetime as dt, io, sys
import requests
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
      "Accept-Language": "tr-TR,tr;q=0.9"}
now = dt.datetime.utcnow() + dt.timedelta(hours=3)
try:
    out = json.load(open("prices.json", encoding="utf-8"))
except Exception:
    out = {}
out.setdefault("hisse", {}); out.setdefault("fon", {})
log = []

def num(s):
    s = str(s).strip().replace(".", "").replace(",", ".")
    try: return float(s)
    except: return None

# BIST: İş Yatırım temel değerler sayfasındaki özet tablo (tüm hisseler, kapanış)
try:
    import pandas as pd
    r = requests.get("https://www.isyatirim.com.tr/tr-tr/analiz/hisse/Sayfalar/Temel-Degerler-Ve-Oranlar.aspx", headers=UA, timeout=60)
    r.raise_for_status()
    n = 0
    for t in pd.read_html(io.StringIO(r.text), decimal=",", thousands="."):
        cols = [str(c) for c in t.columns]
        kc = next((c for c in cols if c.strip().lower() == "kod"), None)
        pc = next((c for c in cols if "kapan" in c.lower()), None)
        if not kc or not pc: continue
        for _, row in t.iterrows():
            k = str(row[kc]).strip().upper(); v = row[pc]
            try: v = float(v)
            except: v = num(v)
            if re.fullmatch(r"[A-Z0-9]{3,6}", k) and v and v > 0:
                out["hisse"][k] = round(v, 4); n += 1
        if n: break
    log.append(f"hisse: {n}")
except Exception as e:
    log.append(f"hisse hata: {e}")

# TEFAS: son 7 günün fiyatları, her fon için en son tarih
try:
    s = requests.Session(); s.headers.update(UA)
    s.get("https://www.tefas.gov.tr/TarihselVeriler.aspx", timeout=60)
    bas = (now - dt.timedelta(days=7)).strftime("%d.%m.%Y"); bit = now.strftime("%d.%m.%Y")
    n = 0
    for tip in ("YAT", "BYF", "EMK"):
        r = s.post("https://www.tefas.gov.tr/api/DB/BindHistoryInfo",
                   data={"fontip": tip, "sfontur": "", "fonkod": "", "fongrup": "", "bastarih": bas, "bittarih": bit,
                         "fonturkod": "", "fonunvantip": "", "strperiod": "1,1,1,1,1,1,1", "islemdurum": "1"},
                   headers={"X-Requested-With": "XMLHttpRequest", "Referer": "https://www.tefas.gov.tr/TarihselVeriler.aspx",
                            "Origin": "https://www.tefas.gov.tr"}, timeout=90)
        r.raise_for_status()
        best = {}
        for x in r.json().get("data", []):
            k = str(x.get("FONKODU", "")).strip().upper(); v = x.get("FIYAT"); t = int(x.get("TARIH") or 0)
            if k and v and float(v) > 0 and (k not in best or t > best[k][0]): best[k] = (t, float(v))
        for k, (t, v) in best.items():
            if k not in out["fon"] or tip == "YAT": out["fon"][k] = round(v, 6)
        n += len(best)
    log.append(f"fon: {n}")
except Exception as e:
    log.append(f"fon hata: {e}")

out["at"] = now.strftime("%Y-%m-%d"); out["time"] = now.strftime("%H:%M")
json.dump(out, open("prices.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(" | ".join(log))
if not out["hisse"] and not out["fon"]: sys.exit(1)
