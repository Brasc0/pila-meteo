#!/usr/bin/env python3
"""Aggiorna i data.json dei comprensori (configurati in comprensori.json) e riepilogo.json per la home senza IA.

Fonti:
- Open-Meteo (senza chiave, uso non commerciale, CC BY 4.0): scelta automatica dei modelli,
  ECMWF IFS e MeteoSwiss ICON-CH2, alla quota di riferimento di ogni comprensorio
- MET Norway / Yr (api.met.no, senza chiave, CC BY 4.0)
- Bollettino meteo del Centro Funzionale della Regione Valle d'Aosta (solo comprensori VdA)
- Bollettini valanghe AINEVA in formato EAWS JSON su static.avalanche.report
- Skilife (Consorzio impianti a fune VdA): stato impianti e piste, dove disponibile

Se una fonte non risponde, la sezione mantiene il dato precedente e viene segnata come incerta.
Solo libreria standard di Python.
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Rome")
NOW = datetime.now(TZ)
OUT = "data.json"
# MET Norway chiede un User-Agent con nome dell'app e un contatto (qui il sito del progetto)
UA = "sci-meteo/1.0 https://github.com/Brasc0/sci-meteo"

# Orari dei run (ora italiana), devono corrispondere al cron del workflow
ORARI = [(0, 13), (6, 20), (8, 37), (9, 17), (11, 43), (14, 13), (17, 20), (20, 13)]

with open("comprensori.json", encoding="utf-8") as _f:
    IMPIANTI = json.load(_f)["impianti"]
GRADI = {"low": 1, "moderate": 2, "considerable": 3, "high": 4, "very_high": 5}
NOMI_GRADO = {1: "debole", 2: "moderato", 3: "marcato", 4: "forte", 5: "molto forte"}
GIORNI = ["Lunedì", "Martedì", "Mercoledì", "Giovedì", "Venerdì", "Sabato", "Domenica"]
WMO = {
    0: "Sereno", 1: "Poco nuvoloso", 2: "Parzialmente nuvoloso", 3: "Coperto",
    45: "Nebbia", 48: "Nebbia con brina", 51: "Pioviggine debole", 53: "Pioviggine",
    55: "Pioviggine intensa", 56: "Pioviggine gelata", 57: "Pioviggine gelata",
    61: "Pioggia debole", 63: "Pioggia", 65: "Pioggia forte", 66: "Pioggia gelata",
    67: "Pioggia gelata forte", 71: "Neve debole", 73: "Neve moderata", 75: "Neve forte",
    77: "Granelli di neve", 80: "Rovesci deboli", 81: "Rovesci", 82: "Rovesci forti",
    85: "Rovesci di neve deboli", 86: "Rovesci di neve forti", 95: "Temporale",
    96: "Temporale con grandine", 99: "Temporale con grandine",
}


def get(url, timeout=45, tentativi=3):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9"})
    for n in range(tentativi):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500:
                raise
            print(f"tentativo {n + 1} fallito per {url}: {e}", file=sys.stderr)
            if n == tentativi - 1:
                raise
            time.sleep(10)
        except Exception as e:
            print(f"tentativo {n + 1} fallito per {url}: {e}", file=sys.stderr)
            if n == tentativi - 1:
                raise
            time.sleep(10)


def fmt_ora(dt):
    return f"{GIORNI[dt.weekday()].lower()} {dt:%d/%m}, ore {dt.hour}:{dt:%M}"


def prossimo_run():
    for d in range(0, 2):
        giorno = (NOW + timedelta(days=d)).date()
        for h, m in ORARI:
            t = datetime(giorno.year, giorno.month, giorno.day, h, m, tzinfo=TZ)
            if t > NOW + timedelta(minutes=30):
                return t
    return None


# ---------- Meteo ----------
GIORNI_METEO = 7
GIORNI_AFFIDABILI = 4  # dal 5° giorno in poi la previsione è segnata come tendenza
FASCE = (("Mattina", "6-12"), ("Pomeriggio", "12-18"), ("Notte", "18-6"))


def fascia_di(day, t):
    """Indice della fascia (0 mattina, 1 pomeriggio, 2 notte) a cui appartiene l'ora t per il giorno day.
    La notte va dalle 18 alle 6 del giorno dopo."""
    d, h = t[:10], int(t[11:13])
    if d == day:
        return 0 if 6 <= h < 12 else 1 if 12 <= h < 18 else 2 if h >= 18 else None
    if d == (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat() and h < 6:
        return 2
    return None


def meteo(c, modello=None):
    # Un giorno in più per avere anche la notte dell'ultimo giorno mostrato
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={c['lat']}&longitude={c['lon']}&elevation={c['quota']}"
        "&daily=temperature_2m_min,temperature_2m_max,snowfall_sum,precipitation_sum,"
        "weather_code,wind_gusts_10m_max"
        "&hourly=snowfall,rain,precipitation_probability,temperature_2m,freezing_level_height"
        f"&timezone=Europe%2FRome&forecast_days={GIORNI_METEO + 1}"
        + (f"&models={modello}" if modello else "")
    )
    d = json.loads(get(url))
    hourly = d["hourly"]
    ore = list(zip(hourly["time"], hourly["snowfall"], hourly["freezing_level_height"],
                   hourly["rain"], hourly["precipitation_probability"], hourly["temperature_2m"]))
    giorni = []
    for i, day in enumerate(d["daily"]["time"][:GIORNI_METEO]):
        if d["daily"]["temperature_2m_min"][i] is None:
            continue  # oltre l'orizzonte del modello (ICON-CH2 arriva a circa 5 giorni)
        dt = datetime.fromisoformat(day)
        fasce = {"mattina": 0.0, "pomeriggio": 0.0, "sera": 0.0}
        zeri = []
        per_fascia = [{"neve": 0.0, "pioggia": 0.0, "prob": [], "temp": []} for _ in FASCE]
        for t, s, z, r, pr, tt in ore:
            k = fascia_di(day, t)
            if k is not None:
                f = per_fascia[k]
                f["neve"] += s or 0
                f["pioggia"] += r or 0
                if pr is not None:
                    f["prob"].append(pr)
                if tt is not None:
                    f["temp"].append(tt)
            if not t.startswith(day):
                continue
            h = int(t[11:13])
            if 6 <= h < 12:
                fasce["mattina"] += s or 0
            elif 12 <= h < 18:
                fasce["pomeriggio"] += s or 0
            elif h >= 18:
                fasce["sera"] += s or 0
            if 6 <= h < 18 and z is not None:
                zeri.append(z)
        quando = [k for k, v in fasce.items() if v >= 0.5]
        neve_cm = round(d["daily"]["snowfall_sum"][i] or 0)
        cielo = WMO.get(d["daily"]["weather_code"][i], "n.d.")
        if quando:
            descr = f"Neve soprattutto: {', '.join(quando)}. Fenomeno più intenso: {cielo.lower()}"
        else:
            descr = f"Fenomeno più intenso: {cielo.lower()}"
        nome = GIORNI[dt.weekday()]
        giorni.append({
            "giorno": f"{nome} {dt.day}",
            "data": day,
            "codice": d["daily"]["weather_code"][i],
            "min": round(d["daily"]["temperature_2m_min"][i]),
            "max": round(d["daily"]["temperature_2m_max"][i]),
            "neveCm": neve_cm,
            "neve": descr,
            "zero": f"{round(min(zeri), -2):.0f}-{round(max(zeri), -2):.0f} m" if zeri else "n.d.",
            "raffiche": round(d["daily"]["wind_gusts_10m_max"][i] or 0),
            "tendenza": i >= GIORNI_AFFIDABILI,
            "fasce": [{
                "nome": nome_f,
                "ore": ore_f,
                "neveCm": round(f["neve"], 1),
                "pioggiaMm": round(f["pioggia"], 1),
                "probabilita": max(f["prob"]) if f["prob"] else None,
                "tMedia": round(sum(f["temp"]) / len(f["temp"])) if f["temp"] else None,
                "completa": len(f["temp"]) >= 6,
            } for (nome_f, ore_f), f in zip(FASCE, per_fascia)],
        })
    if not giorni:
        raise ValueError("nessun giorno disponibile")
    return giorni


# ---------- MET Norway / Yr ----------
YR = {
    "clearsky": ("Sereno", 0), "fair": ("Poco nuvoloso", 1), "partlycloudy": ("Parzialmente nuvoloso", 2),
    "cloudy": ("Coperto", 3), "fog": ("Nebbia", 45),
    "lightrain": ("Pioggia debole", 61), "rain": ("Pioggia", 63), "heavyrain": ("Pioggia forte", 65),
    "lightrainshowers": ("Rovesci deboli", 80), "rainshowers": ("Rovesci", 81), "heavyrainshowers": ("Rovesci forti", 82),
    "lightsleet": ("Pioggia mista a neve debole", 66), "sleet": ("Pioggia mista a neve", 66), "heavysleet": ("Pioggia mista a neve forte", 67),
    "lightsleetshowers": ("Rovesci di pioggia mista a neve", 66), "sleetshowers": ("Rovesci di pioggia mista a neve", 66),
    "heavysleetshowers": ("Rovesci forti di pioggia mista a neve", 67),
    "lightsnow": ("Neve debole", 71), "snow": ("Neve moderata", 73), "heavysnow": ("Neve forte", 75),
    "lightsnowshowers": ("Rovesci di neve deboli", 85), "snowshowers": ("Rovesci di neve", 85), "heavysnowshowers": ("Rovesci di neve forti", 86),
}


def yr_simbolo(code):
    base = (code or "").split("_")[0]
    if "thunder" in base:
        return ("Temporale", 95)
    return YR.get(base, ("n.d.", None))


def meteo_yr(c):
    """Previsione MET Norway. Non dà i cm di neve: li stimo come 1 cm per ogni mm di precipitazione
    quando il simbolo è neve o la temperatura è sotto +0,5 °C (rapporto 10:1, solo indicativo)."""
    url = (f"https://api.met.no/weatherapi/locationforecast/2.0/complete"
           f"?lat={c['lat']:.4f}&lon={c['lon']:.4f}&altitude={c['quota']}")
    ts = json.loads(get(url))["properties"]["timeseries"]
    periodi = []  # (inizio locale, ore, mm, simbolo, temp)
    fine = None
    for e in ts:
        t = datetime.fromisoformat(e["time"].replace("Z", "+00:00")).astimezone(TZ)
        if fine and t < fine:
            continue
        dati = e["data"]
        temp = dati["instant"]["details"].get("air_temperature")
        for chiave, ore in (("next_1_hours", 1), ("next_6_hours", 6)):
            blocco = dati.get(chiave)
            if blocco and "precipitation_amount" in blocco.get("details", {}):
                periodi.append((t, ore, blocco["details"]["precipitation_amount"], blocco["summary"]["symbol_code"], temp))
                fine = t + timedelta(hours=ore)
                break
    giorni = []
    oggi = NOW.date()
    for i in range(GIORNI_METEO):
        g = oggi + timedelta(days=i)
        day = g.isoformat()
        per_fascia = [{"neve": 0.0, "pioggia": 0.0, "temp": [], "ore": 0} for _ in FASCE]
        temps, simboli = [], []
        for t, ore, mm, sym, temp in periodi:
            k = fascia_di(day, t.strftime("%Y-%m-%dT%H:%M"))
            if t.date() == g and temp is not None:
                temps.append(temp)
            if k is None:
                continue
            f = per_fascia[k]
            neve = "snow" in sym or (temp is not None and temp < 0.5 and "rain" not in sym)
            f["neve" if neve else "pioggia"] += mm
            f["ore"] += ore
            if temp is not None:
                f["temp"].append(temp)
            if t.date() == g:
                simboli.append((mm, sym))
        if not temps or not simboli:
            continue
        sym = max(simboli, key=lambda x: x[0])[1] if any(m for m, _ in simboli) else simboli[len(simboli) // 2][1]
        cielo, codice = yr_simbolo(sym)
        neve_giorno = sum(f["neve"] for f in per_fascia[:2])  # mattina e pomeriggio del giorno
        neve_giorno += sum(mm for t, ore, mm, s2, tt in periodi
                           if t.date() == g and (t.hour < 6 or t.hour >= 18)
                           and ("snow" in s2 or (tt is not None and tt < 0.5 and "rain" not in s2)))
        nome = GIORNI[g.weekday()]
        quando = [n.lower() for (n, _), f in zip(FASCE, per_fascia) if f["neve"] >= 0.5]
        descr = (f"Neve soprattutto: {', '.join(quando)}. " if quando else "") + f"Fenomeno più intenso: {cielo.lower()}"
        giorni.append({
            "giorno": f"{nome} {g.day}", "data": day, "codice": codice,
            "min": round(min(temps)), "max": round(max(temps)),
            "neveCm": round(neve_giorno), "neve": descr, "zero": "n.d.", "raffiche": None,
            "tendenza": i >= GIORNI_AFFIDABILI,
            "fasce": [{
                "nome": nome_f, "ore": ore_f,
                "neveCm": round(f["neve"], 1), "pioggiaMm": round(f["pioggia"], 1),
                "probabilita": None,
                "tMedia": round(sum(f["temp"]) / len(f["temp"])) if f["temp"] else None,
                "completa": f["ore"] >= 5,
            } for (nome_f, ore_f), f in zip(FASCE, per_fascia)],
        })
    if not giorni:
        raise ValueError("nessun giorno disponibile")
    return giorni


# ---------- Bollettino Centro Funzionale VdA ----------
CF_URL = "https://cf.regione.vda.it/it/bollettino-meteo"
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
RE_GIORNO = re.compile(r"^(Lunedì|Martedì|Mercoledì|Giovedì|Venerdì|Sabato|Domenica) (\d{1,2}) (\w+) (\d{4})$")


def righe_testo(pagina):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", pagina)
    s = re.sub(r"(?s)<!--.*?-->", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|h\d|li|tr|td|th|strong|span)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return [r for r in (re.sub(r"\s+", " ", x).strip() for x in s.split("\n")) if r]


def dopo(righe, etichetta, n=1):
    """Le n righe che seguono la prima riga uguale a etichetta (None se manca)."""
    for i, r in enumerate(righe):
        if r == etichetta and i + n < len(righe):
            return righe[i + 1:i + 1 + n]
    return None


def cfvda():
    righe = righe_testo(get(CF_URL))
    inizio = next(i for i, r in enumerate(righe) if r == "Bollettino meteorologico")
    righe = righe[inizio:]
    emesso = None
    if righe[1].startswith("Emesso") and len(righe) > 2:
        emesso = (righe[1].replace("Emesso ", "") + " " + righe[2]).strip()
    situazione = (dopo(righe, "Situazione generale") or [None])[0]
    fine = next((i for i, r in enumerate(righe) if r == "Tendenza successiva"), len(righe))
    starts = [i for i, r in enumerate(righe[:fine]) if RE_GIORNO.match(r)]
    giorni = []
    for k, a in enumerate(starts):
        b = starts[k + 1] if k + 1 < len(starts) else fine
        blocco = righe[a:b]
        m = RE_GIORNO.match(blocco[0])
        mese = MESI.index(m.group(3).lower()) + 1
        data = f"{m.group(4)}-{mese:02d}-{int(m.group(2)):02d}"

        def campo(nome):
            v = dopo(blocco, nome)
            return v[0] if v else None

        def minmax(loc):
            v = dopo(blocco, loc, 2)
            if v and all(re.fullmatch(r"-?\d+ °C", x) for x in v):
                return {"min": int(v[0].split()[0]), "max": int(v[1].split()[0])}
            return None

        giorni.append({
            "giorno": f"{m.group(1)} {int(m.group(2))}",
            "data": data,
            "previsione": campo("Previsione"),
            "temperature": campo("Temperature"),
            "venti": campo("Venti"),
            "zeroTermico": (campo("Zero Termico:") or "").replace("»", "→").replace("m", " m").strip() or None,
            "temp1500": (campo("Temp 1500 m:") or "").replace("»", "→") or None,
            "temp3000": (campo("Temp 3000 m:") or "").replace("»", "→") or None,
            "aosta": minmax("Aosta"),
            "cogne": minmax("Cogne"),
            "segnalazioni": campo("Segnalazioni"),
        })
    if not giorni or not any(g["previsione"] for g in giorni):
        raise ValueError("struttura del bollettino cambiata")
    tendenza = None
    if fine < len(righe):
        coda = righe[fine + 1:]
        date = [r for r in coda[:6] if re.match(r"^[A-Z]{3} \d{1,2} [A-Z]{3} \d{4}$", r)]
        testo_t = (dopo(coda, "Attendibilità") or [None])[0]
        if testo_t:
            tendenza = {"giorni": [d.title() for d in date], "testo": testo_t}
    return {"emesso": emesso, "situazione": situazione, "giorni": giorni,
            "tendenza": tendenza, "url": CF_URL}


# ---------- Valanghe ----------
_BOLLETTINI = {}


def bollettino(giorno, regione):
    s = giorno.isoformat()
    chiave = (s, regione)
    if chiave not in _BOLLETTINI:
        try:
            _BOLLETTINI[chiave] = json.loads(get(f"https://static.avalanche.report/eaws_bulletins/{s}/{s}-{regione}.json"))
        except Exception:
            _BOLLETTINI[chiave] = None
    return _BOLLETTINI[chiave]


def descrivi(bul):
    ratings = bul.get("dangerRatings", [])
    gmax = max((GRADI.get(r.get("mainValue"), 0) for r in ratings), default=0)
    parti = []
    for r in ratings:
        n = GRADI.get(r.get("mainValue"))
        if not n:
            continue
        el = r.get("elevation") or {}
        if el.get("lowerBound"):
            q = f"sopra {el['lowerBound']} m"
        elif el.get("upperBound"):
            q = f"sotto {el['upperBound']} m"
        else:
            q = "a tutte le quote"
        per = {"earlier": " (mattina)", "later": " (pomeriggio)"}.get(r.get("validTimePeriod"), "")
        parti.append(f"{n} {NOMI_GRADO[n]} {q}{per}")
    return gmax, "; ".join(parti) or "n.d."


def valanghe(c):
    zone = c["valanghe"]["zone"]
    regioni = sorted({z[:5] for z in zone})  # es. IT-21, IT-23
    oggi = NOW.date()
    out = []
    for g in (oggi, oggi + timedelta(days=1), oggi + timedelta(days=2)):
        bul_tutti = []
        for regione in regioni:
            b = bollettino(g, regione)
            if b:
                bul_tutti += b.get("bulletins", [])
        if not bul_tutti:
            continue
        trovati = []  # un bollettino per zona; zone diverse possono avere bollettini diversi
        for zid, znome in zone.items():
            for bul in bul_tutti:
                if zid in {r.get("regionID") for r in bul.get("regions", [])}:
                    if not any(x[0] is bul for x in trovati):
                        trovati.append((bul, [znome]))
                    else:
                        next(x for x in trovati if x[0] is bul)[1].append(znome)
                    break
        if not trovati:
            continue
        parti, gmax, pubs = [], 0, []
        for bul, nomi in trovati:
            m, det = descrivi(bul)
            gmax = max(gmax, m)
            parti.append((f"{' e '.join(nomi)}: " if len(trovati) > 1 else "") + det)
            pubs.append(datetime.fromisoformat(bul["publicationTime"].replace("Z", "+00:00")).astimezone(TZ))
        out.append({
            "giorno": f"{GIORNI[g.weekday()]} {g.day}",
            "data": g.isoformat(),
            "max": gmax,
            "dettaglio": " · ".join(parti),
            "pubblicato": fmt_ora(max(pubs)),
            "url": f"https://static.avalanche.report/eaws_bulletins/{g.isoformat()}/{g.isoformat()}-{regioni[0]}.json",
        })
    if not out:
        raise RuntimeError("nessun bollettino valanghe trovato")
    return out


# ---------- Impianti ----------
def testo(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def skilife_area(slug, cerca=None):
    page = get(f"https://www.skilife.ski/{slug}/piste-e-impianti/")
    t = testo(page)

    def coppia(label):
        m = re.search(label + r"\s+(\d+)\s*/\s*(\d+)", t)
        if not m:
            raise RuntimeError("non trovato: " + label)
        return int(m.group(1)), int(m.group(2))

    ia, it = coppia("Impianti aperti")
    pa, pt = coppia("Piste aperte")
    m = re.search(r"Impianti fuori servizio\s+(\d+)\s+Ultimo aggiornamento:\s*(\d\d-\d\d-\d{4} \d\d:\d\d)", t)
    agg = datetime.strptime(m.group(2), "%d-%m-%Y %H:%M").replace(tzinfo=TZ) if m else None

    # Tabella impianti
    lift = page.split('id="cdh-lift"', 1)
    aperti, chiusi = [], []
    if len(lift) == 2:
        for blocco in re.findall(r'<tr class="accordion-header">(.*?)</tr>', lift[1], re.S):
            celle = re.findall(r"<td[^>]*>(.*?)</td>", blocco, re.S)
            if len(celle) < 2:
                continue
            nome = re.sub(r"^\d+\s*-\s*", "", testo(celle[0]))
            stato = testo(celle[1]).lower()
            (aperti if stato.startswith("aperto") else chiusi).append(nome)

    # Tabella piste (versione desktop, prima del blocco impianti)
    piste_chiuse = []
    slope = page.split('id="cdh-slope"', 1)
    if len(slope) == 2:
        desk = slope[1].split("cdh-table-mobile", 1)[0]
        for riga in re.findall(r"<tr>(.*?)</tr>", desk, re.S):
            celle = re.findall(r"<td[^>]*>(.*?)</td>", riga, re.S)
            if len(celle) >= 3 and testo(celle[2]).lower().startswith("chiuso"):
                piste_chiuse.append(testo(celle[0]))

    if len(aperti) + len(chiusi) != it:
        print(f"avviso: elenco impianti {len(aperti)}+{len(chiusi)} diverso dal totale {it}", file=sys.stderr)

    neve = re.search(r"Bollettino Neve e Temperature\s+(\d+)\s*cm", t)
    tele = next((n for n in aperti + chiusi if cerca in n.lower()), None) if cerca else None
    return {
        "aperti": ia, "totale": it,
        "piste": {"aperte": pa, "totale": pt},
        "listaAperti": aperti, "listaChiusi": chiusi,
        "pisteChiuse": piste_chiuse,
        "neveSuoloCm": int(neve.group(1)) if neve else None,
        "telecabinaAperta": (tele in aperti) if tele else None,
        "agg": agg,
    }


def impianti_skilife(c):
    aree = c["skilife"] if isinstance(c["skilife"], list) else [{"slug": c["skilife"], "nome": None}]
    cerca = (c.get("telecabina") or {}).get("cerca")
    parti = [(a, skilife_area(a["slug"], cerca)) for a in aree]
    multi = len(parti) > 1

    def pref(a, lista):
        return [f"{a['nome']}: {x}" for x in lista] if multi else lista

    date = [d["agg"] for _, d in parti if d["agg"]]
    neve = [(a["nome"], d["neveSuoloCm"]) for a, d in parti if d["neveSuoloCm"] is not None]
    out = {
        "fonte": "Skilife",
        "aperti": sum(d["aperti"] for _, d in parti), "totale": sum(d["totale"] for _, d in parti),
        "piste": {"aperte": sum(d["piste"]["aperte"] for _, d in parti),
                  "totale": sum(d["piste"]["totale"] for _, d in parti)},
        "listaAperti": [x for a, d in parti for x in pref(a, d["listaAperti"])],
        "listaChiusi": [x for a, d in parti for x in pref(a, d["listaChiusi"])],
        "pisteChiuse": [x for a, d in parti for x in pref(a, d["pisteChiuse"])],
        "neveSuoloCm": min(v for _, v in neve) if neve else None,
        "telecabinaAperta": parti[0][1]["telecabinaAperta"],
        "aggiornatoFonte": fmt_ora(min(date)) if date else "ora non indicata",
        "vecchio": bool(date and NOW - min(date) > timedelta(hours=20)),
    }
    if multi:
        out["perArea"] = [{"nome": a["nome"], "aperti": d["aperti"], "totale": d["totale"],
                           "piste": d["piste"], "neveSuoloCm": d["neveSuoloCm"]} for a, d in parti]
        if neve:
            out["neveSuoloTesto"] = ", ".join(f"{n} {v} cm" for n, v in neve)
    return out


def impianti_bormio(c):
    """Pagina ufficiale bormioski.eu: tabella impianti e piste (solo il settore Bormio, non S. Colombano)."""
    url = "https://www.bormioski.eu/en/info-lifts-and-slopes/"
    t = testo(re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", get(url)))
    i = t.find("Bormio Cima Piazzi-San Colombano StatoTipo")
    if i < 0:
        i = t.find("StatoTipo")
    blocco = t[i:]
    seconda = blocco.find("StatoTipo", blocco.find("StatoTipo") + 9)
    lift = blocco[:seconda] if seconda > 0 else blocco
    tipi = r"(Cabinovia|Funivia|Seggiovia \d posti|Tappeto|Sciovia|Telecabina|Skilift)"
    aperti, chiusi = [], []
    for m in re.finditer(r"(Aperto|Chiuso) (\d+) (.+?) " + tipi, lift):
        (aperti if m.group(1) == "Aperto" else chiusi).append(f"{m.group(3).strip(' -')} ({m.group(4).lower()})")
    piste_ap, piste_ch = [], []
    for m in re.finditer(r"([A-Z]\d?) (.+?) (Blu|Rossa|Nera) (\S+) (Bormio|S\. Colombano) ", t):
        if m.group(5) != "Bormio":
            continue
        nome = f"{m.group(1)} {m.group(2)}"
        (piste_ap if m.group(4) == "Aperto" else piste_ch).append(nome)
    if len(aperti) + len(chiusi) < 5 or len(piste_ap) + len(piste_ch) < 10:
        raise RuntimeError("struttura della pagina bormioski.eu cambiata")
    return {
        "fonte": "bormioski.eu", "aperti": len(aperti), "totale": len(aperti) + len(chiusi),
        "piste": {"aperte": len(piste_ap), "totale": len(piste_ap) + len(piste_ch)},
        "listaAperti": aperti, "listaChiusi": chiusi, "pisteChiuse": piste_ch,
        "neveSuoloCm": None, "telecabinaAperta": None,
        "aggiornatoFonte": "letto il " + fmt_ora(NOW) + ", la pagina non indica l'ora del dato", "vecchio": False,
    }


def impianti_san_domenico(c):
    """Pagina ufficiale san-domenico.com, Situazione impianti."""
    url = "https://www.san-domenico.com/inverno/info-live/situazione-impianti/"
    t = testo(re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", get(url)))
    a = t.find("Stato impianti")
    b = t.find("Stato piste", a)
    e = t.find("Mappa invernale", b)
    if a < 0 or b < 0:
        raise RuntimeError("struttura della pagina san-domenico.com cambiata")
    aperti, chiusi, piste_ap, piste_ch = [], [], [], []
    for m in re.finditer(r"(?:Artboard(?: Copy)?(?: \d+)?\s+)?(?:[A-Z]{2,4}\d\s+)?(.+?) (Aperto|Chiuso) \d+ m", t[a + 14:b]):
        nome = re.sub(r"^.*?Dislivello\W*", "", m.group(1)).strip()
        nome = re.sub(r"^Artboard( Copy)?( \d+)?\s*", "", nome)
        nome = re.sub(r"^[A-Z]{2,4}\d\s+", "", nome)
        (aperti if m.group(2) == "Aperto" else chiusi).append(nome)
    for m in re.finditer(r"(.+?) (Aperto|Chiuso) \d+ m", t[b + 11:e if e > 0 else None]):
        nome = re.sub(r"^.*?Dislivello\W*", "", m.group(1)).strip()
        (piste_ap if m.group(2) == "Aperto" else piste_ch).append(nome)
    if len(aperti) + len(chiusi) < 3 or len(piste_ap) + len(piste_ch) < 5:
        raise RuntimeError("struttura della pagina san-domenico.com cambiata")
    return {
        "fonte": "san-domenico.com", "aperti": len(aperti), "totale": len(aperti) + len(chiusi),
        "piste": {"aperte": len(piste_ap), "totale": len(piste_ap) + len(piste_ch)},
        "listaAperti": aperti, "listaChiusi": chiusi, "pisteChiuse": piste_ch,
        "neveSuoloCm": None, "telecabinaAperta": None,
        "aggiornatoFonte": "letto il " + fmt_ora(NOW) + ", la pagina non indica l'ora del dato", "vecchio": False,
    }


FONTI_IMPIANTI = {"bormio": impianti_bormio, "san-domenico": impianti_san_domenico}


def impianti(c):
    if c.get("skilife"):
        return impianti_skilife(c)
    return FONTI_IMPIANTI[c["impiantiUfficiali"]](c)


def ha_impianti(c):
    return bool(c.get("skilife") or c.get("impiantiUfficiali"))


# ---------- Sintesi: solo dati, nessuna soglia ----------
def sintesi(c, imp, val, giorni):
    frasi = []
    if imp:
        frasi.append(f"Impianti aperti {imp['aperti']} su {imp['totale']}, piste {imp['piste']['aperte']} su {imp['piste']['totale']} ({imp.get('fonte', 'Skilife')}, {imp['aggiornatoFonte']}).")
        if imp.get("telecabinaAperta") is not None:
            frasi.append(c["telecabina"]["nome"] + (" aperta." if imp["telecabinaAperta"] else " chiusa."))
    elif not ha_impianti(c):
        frasi.append("Stato impianti non disponibile in automatico.")
    if val:
        frasi.append("Pericolo valanghe: " + "; ".join(f"{v['giorno']} grado massimo {v['max']}" for v in val) + ".")
    if giorni:
        quota = f"{c['quota']:,}".replace(",", ".")
        frasi.append(f"Neve prevista a {quota} m: " + ", ".join(f"{g['giorno']} {g['neveCm']} cm" for g in giorni[:3]) + " (Open-Meteo).")
    return " ".join(frasi)


def percorso(c, nome):
    return f"{c['cartella']}/{nome}"


_CF = {}


def cfvda_una_volta(c):
    if "dato" not in _CF:
        try:
            _CF["dato"] = cfvda()
        except Exception as e:
            _CF["dato"] = e
    if isinstance(_CF["dato"], Exception):
        raise _CF["dato"]
    return _CF["dato"]


def aggiorna(c):
    out = percorso(c, "data.json")
    try:
        with open(out, encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = {}
    fonti = [
        ("meteo", lambda: meteo(c)),
        ("meteoEcmwf", lambda: meteo(c, "ecmwf_ifs")),
        ("meteoCh2", lambda: meteo(c, "meteoswiss_icon_ch2")),
        ("meteoYr", lambda: meteo_yr(c)),
        ("valanghe", lambda: valanghe(c)),
    ]
    if c.get("cfvda"):
        fonti.append(("cfvda", lambda: cfvda_una_volta(c)))
    if ha_impianti(c):
        fonti.append(("impianti", lambda: impianti(c)))
    errori = []
    r = {}
    for nome, fn in fonti:
        try:
            r[nome] = fn()
            r[nome + "Ora"] = fmt_ora(NOW)
            r[nome + "Errore"] = None
        except Exception as e:
            print(f"errore {c['id']} {nome}: {e}", file=sys.stderr)
            errori.append(nome)
            r[nome] = old.get(nome)
            r[nome + "Ora"] = old.get(nome + "Ora")
            r[nome + "Errore"] = "Fonte non raggiungibile: mostro il dato precedente" + (
                f" ({old.get(nome + 'Ora')})" if old.get(nome + "Ora") else "")
    r.setdefault("impianti", None)
    prox = prossimo_run()
    data = {
        "aggiornato": fmt_ora(NOW),
        "aggiornatoIso": NOW.isoformat(timespec="seconds"),
        "prossimo": fmt_ora(prox) if prox else "n.d.",
        "impianto": {k: c.get(k) for k in ("id", "nome", "sottotitolo", "zona", "quota", "notaImpianti")},
        "sintesi": sintesi(c, r["impianti"], r["valanghe"], r["meteo"]),
        **r,
        "zoneValanghe": list(c["valanghe"]["zone"].values()),
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"{c['id']}: errori {errori or 'nessuno'}")
    return data, len(errori) == len(fonti)


def scheda_home(c, d):
    imp = d.get("impianti") or None
    oggi = NOW.date().isoformat()
    giorni = [g for g in (d.get("meteo") or []) if g.get("data", "") >= oggi]
    val = next((v for v in (d.get("valanghe") or []) if v.get("data") == oggi), None)
    return {
        "id": c["id"], "nome": c["nome"], "sottotitolo": c.get("sottotitolo"), "zona": c["zona"],
        "quota": c["quota"], "url": c["cartella"] + "/",
        "impAperti": imp["aperti"] if imp else None, "impTotale": imp["totale"] if imp else None,
        "pisteAperte": imp["piste"]["aperte"] if imp else None, "pisteTotale": imp["piste"]["totale"] if imp else None,
        "suolo": imp.get("neveSuoloCm") if imp else None,
        "suoloTesto": imp.get("neveSuoloTesto") if imp else None,
        "impiantiFonte": imp["aggiornatoFonte"] if imp else None,
        "fonteImpianti": imp.get("fonte", "Skilife") if imp else None,
        "neve3gg": sum(g.get("neveCm") or 0 for g in giorni[:3]) if giorni else None,
        "neve7gg": sum(g.get("neveCm") or 0 for g in giorni[:7]) if giorni else None,
        "valanghe": val["max"] if val else None,
    }


def main():
    schede, giu = [], []
    for c in IMPIANTI:
        d, tutto_giu = aggiorna(c)
        schede.append(scheda_home(c, d))
        giu.append(tutto_giu)
    with open("riepilogo.json", "w", encoding="utf-8") as f:
        json.dump({"aggiornato": fmt_ora(NOW), "impianti": schede}, f, ensure_ascii=False, indent=1)
    # Fallisce solo se tutte le fonti di tutti i comprensori sono giù, così GitHub avvisa via email
    if all(giu):
        sys.exit(1)


if __name__ == "__main__":
    main()
