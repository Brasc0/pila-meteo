#!/usr/bin/env python3
"""Aggiorna data.json per la pagina Pila senza IA.

Fonti:
- Open-Meteo (previsioni a 1.800 m, senza chiave, uso non commerciale, CC BY 4.0):
  modello automatico "best match" e modello italiano ICON-2I (ItaliaMeteo-ARPAE)
- Bollettino meteo del Centro Funzionale della Regione Valle d'Aosta (testo dei previsori)
- Bollettino valanghe AINEVA Valle d'Aosta, formato EAWS JSON su static.avalanche.report
- Skilife (Consorzio impianti a fune VdA): stato impianti e piste di Pila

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
UA = "pila-meteo/1.0 (pagina personale, aggiornamento 8 volte al giorno)"

# Orari dei run (ora italiana), devono corrispondere al cron del workflow
ORARI = [(0, 13), (6, 20), (8, 37), (9, 17), (11, 43), (14, 13), (17, 20), (20, 13)]

LAT, LON, QUOTA = 45.734, 7.317, 1800
ZONE_VALANGHE = {
    "IT-23-AO-12": "Val di Cogne-Aymavilles",
    "IT-23-AO-04": "Pollein-Saint-Marcel",
}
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


def meteo(modello=None):
    # Un giorno in più per avere anche la notte dell'ultimo giorno mostrato
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LAT}&longitude={LON}&elevation={QUOTA}"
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
            continue  # oltre l'orizzonte del modello (ICON-2I arriva a circa 3 giorni)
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


def meteo_icon2i():
    return meteo("italia_meteo_arpae_icon_2i")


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
def bollettino(giorno):
    s = giorno.isoformat()
    try:
        return json.loads(get(f"https://static.avalanche.report/eaws_bulletins/{s}/{s}-IT-23.json"))
    except Exception:
        return None


def valanghe():
    oggi = NOW.date()
    out = []
    for g in (oggi, oggi + timedelta(days=1), oggi + timedelta(days=2)):
        b = bollettino(g)
        if not b:
            continue
        for bul in b.get("bulletins", []):
            ids = {r.get("regionID") for r in bul.get("regions", [])}
            if not ids & set(ZONE_VALANGHE):
                continue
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
            pub = datetime.fromisoformat(bul["publicationTime"].replace("Z", "+00:00")).astimezone(TZ)
            nome = GIORNI[g.weekday()]
            out.append({
                "giorno": f"{nome} {g.day}",
                "data": g.isoformat(),
                "max": gmax,
                "dettaglio": "; ".join(parti) or "n.d.",
                "pubblicato": fmt_ora(pub),
                "url": f"https://static.avalanche.report/eaws_bulletins/{g.isoformat()}/{g.isoformat()}-IT-23.json",
            })
            break
    if not out:
        raise RuntimeError("nessun bollettino valanghe trovato")
    return out


# ---------- Impianti ----------
def testo(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def impianti():
    page = get("https://www.skilife.ski/pila/piste-e-impianti/")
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
    tele = next((n for n in aperti + chiusi if "aosta" in n.lower()), None)
    return {
        "aperti": ia, "totale": it,
        "piste": {"aperte": pa, "totale": pt},
        "listaAperti": aperti, "listaChiusi": chiusi,
        "pisteChiuse": piste_chiuse,
        "neveSuoloCm": int(neve.group(1)) if neve else None,
        "telecabinaAperta": (tele in aperti) if tele else None,
        "aggiornatoFonte": fmt_ora(agg) if agg else "ora non indicata",
        "vecchio": bool(agg and NOW - agg > timedelta(hours=20)),
    }


# ---------- Sintesi: solo dati, nessuna soglia ----------
def sintesi(imp, val, giorni):
    frasi = []
    if imp:
        frasi.append(f"{imp['aperti']} impianti aperti su {imp['totale']}, {imp['piste']['aperte']} piste su {imp['piste']['totale']} (Skilife, {imp['aggiornatoFonte']}).")
        if imp.get("telecabinaAperta") is not None:
            frasi.append("Telecabina Aosta-Pila " + ("aperta." if imp["telecabinaAperta"] else "chiusa."))
    if val:
        frasi.append("Pericolo valanghe: " + "; ".join(f"{v['giorno']} grado massimo {v['max']}" for v in val) + ".")
    if giorni:
        frasi.append("Neve prevista a 1.800 m: " + ", ".join(f"{g['giorno']} {g['neveCm']} cm" for g in giorni[:3]) + " (modello Open-Meteo).")
    return " ".join(frasi)


def main():
    try:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = {}

    errori = []
    risultati = {}
    fonti = (("meteo", meteo), ("meteoIcon2i", meteo_icon2i), ("cfvda", cfvda),
             ("valanghe", valanghe), ("impianti", impianti))
    for nome, fn in fonti:
        try:
            risultati[nome] = fn()
            risultati[nome + "Ora"] = fmt_ora(NOW)
            risultati[nome + "Errore"] = None
        except Exception as e:
            print(f"errore {nome}: {e}", file=sys.stderr)
            errori.append(nome)
            risultati[nome] = old.get(nome)
            risultati[nome + "Ora"] = old.get(nome + "Ora")
            risultati[nome + "Errore"] = "Fonte non raggiungibile: mostro il dato precedente" + (
                f" ({old.get(nome + 'Ora')})" if old.get(nome + "Ora") else "")

    prox = prossimo_run()
    data = {
        "aggiornato": fmt_ora(NOW),
        "aggiornatoIso": NOW.isoformat(timespec="seconds"),
        "prossimo": fmt_ora(prox) if prox else "n.d.",
        "sintesi": sintesi(risultati["impianti"], risultati["valanghe"], risultati["meteo"]),
        **risultati,
        "zoneValanghe": list(ZONE_VALANGHE.values()),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"ok, errori: {errori or 'nessuno'}")
    # Fallisce solo se tutte le fonti sono giù, così GitHub avvisa via email
    if len(errori) == len(fonti):
        sys.exit(1)


if __name__ == "__main__":
    main()
