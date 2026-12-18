#!/usr/bin/env python3
"""Arricchisce gli estratti mensili e produce il JSON multi-anno per il sito."""
import csv, glob, os, re, json, html, zipfile, io, collections, statistics, unicodedata

csv.field_size_limit(10_000_000)
ANNI   = sorted({os.path.basename(f)[12:16] for f in glob.glob("output/accoglienza_*_[01]*.csv")})  # solo anni con estratti
ANNI_ESITO = {a for a in ANNI if a >= "2024"}  # esiti attendibili dal 2024
SOGLIA = 140000
Z_AGG  = "dati-grezzi/aggiudicazioni_csv.zip"
Z_VIN  = "dati-grezzi/aggiudicatari_csv.zip"
OUTJS  = "sito/data/province-lite.json"
ESCLUSI = "script/esclusi.csv"  # CIG selezionati dal filtro ma estranei all'accoglienza, esclusi a mano
NON_ATTENDIBILI = "script/importi_non_attendibili.csv"  # CIG con importo ANAC non attendibile e senza riscontro nella fonte: «n.d.»
OUTDIR_PROV = "sito/data/provincia"
OUTDIR_CSV = "sito/public/dati"
OUTDIR_ENTI = "sito/data/ente"
OUTENTI = "sito/data/enti.json"
CAMPI_ANNO_LITE = ("affidamenti", "quota_diretti", "importo_mediano", "enti_gestori")

def pulisci(v):
    return re.sub(r"\s+", " ", html.unescape(v or "")).strip()

def slug(nome):
    s = unicodedata.normalize("NFD", nome.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s

# --- 1. carica gli estratti mensili -----------------------------------------
esclusi = {r["cig"] for r in csv.DictReader(open(ESCLUSI, encoding="utf-8"))}
scartati = set()
righe = []
visti = set()  # ANAC ripete alcuni CIG negli estratti (stesso CIG con più CPV, o righe identiche): vale la prima riga
for a in ANNI:
    for f in sorted(glob.glob(f"output/accoglienza_{a}_[01]*.csv")):
        if "_completo" in f: continue
        for r in csv.DictReader(open(f)):
            if r["cig"] in esclusi:
                scartati.add(r["cig"]); continue
            if r["cig"] in visti: continue
            visti.add(r["cig"])
            r["anno"] = a
            r["oggetto_gara"]  = pulisci(r.get("oggetto_gara"))
            r["oggetto_lotto"] = pulisci(r.get("oggetto_lotto"))
            righe.append(r)
print(f"righe caricate: {len(righe):,}")
print(f"CIG esclusi a mano: {len(scartati)} di {len(esclusi)}" + (f" (non trovati: {sorted(esclusi - scartati)})" if scartati != esclusi else ""))
cig = {r["cig"] for r in righe}

# --- 2. una sola passata su ciascun archivio --------------------------------
def data_zip(percorso):
    with zipfile.ZipFile(percorso) as z:
        return "%04d%02d%02d" % z.infolist()[0].date_time[:3]

def data_archivi(percorsi):
    """Data più recente (AAAA-MM-GG) fra gli archivi letti: dal nome per gli aggiornamenti, dallo zip per il completo."""
    d = max(os.path.basename(f)[:8] if os.path.basename(f)[:1] == "2" else data_zip(f) for f in percorsi)
    return f"{d[:4]}-{d[4:6]}-{d[6:]}"

def archivi(completo):
    """Aggiornamenti mensili ANAC (AAAAMMGG-nome.zip) dal più recente, poi il file completo."""
    cartella, nome = os.path.split(completo)
    data_completo = data_zip(completo)  # gli aggiornamenti anteriori sono già inclusi
    nuovi = [f for f in glob.glob(os.path.join(cartella, f"2*-{nome}")) if os.path.basename(f)[:8] > data_completo]
    return sorted(nuovi, reverse=True) + [completo]

def scorri(percorsi, chiavi):
    trovati = {}  # vale la prima occorrenza: l'archivio più recente prevale
    for percorso in percorsi:
        print(f"  {percorso}")
        with zipfile.ZipFile(percorso) as z:
            nome = [n for n in z.namelist() if n.endswith(".csv")][0]
            with z.open(nome) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"),
                                        delimiter=";", quotechar='"'):
                    c = (r.get("cig") or "").strip()
                    if c in cig and c not in trovati:
                        if "tipo_soggetto" in r and "STAZIONE APPALTANTE" in (r.get("tipo_soggetto") or "").upper():
                            continue
                        trovati[c] = {k: (r.get(v) or "").strip() for k, v in chiavi.items()}
    return trovati

print("lettura aggiudicazioni...")
arch_agg = archivi(Z_AGG)
agg = scorri(arch_agg, {"importo_aggiudicazione": "importo_aggiudicazione",
                     "ribasso": "ribasso_aggiudicazione",
                     "criterio": "criterio_aggiudicazione",
                     "n_offerte": "numero_offerte_ammesse"})
print(f"  {len(agg):,} aggiudicazioni")

# Aggiudicatari: ANAC scrive una riga per ogni soggetto. Un contratto vinto da un raggruppamento, da un consorzio
# o, in un accordo quadro, da più operatori ha più righe con lo stesso CIG: si tengono tutte. La regola «vale il primo»
# resta solo fra archivi (per ogni CIG si usano le righe dell'archivio più recente che lo contiene).
RUOLI = (("MANDATARIA", "capogruppo"), ("MANDANTE", "mandante"), ("CONSORZIATO", "consorziata"),
         ("AUSILIARIA", "ausiliaria"), ("MONOSOGGETTIVO", "singolo"), ("CONSORZIO", "consorzio"))
ORDINE_RUOLO = {"capogruppo": 0, "consorzio": 1, "singolo": 2, None: 3, "mandante": 4, "consorziata": 5, "ausiliaria": 6}

def ruolo_breve(v):
    v = (v or "").upper()
    return next((breve for chiave, breve in RUOLI if chiave in v), None)

def forma(membri):
    """raggruppamento (capogruppo e mandanti, o ATI), consorzio, più aggiudicatari distinti (accordi quadro), None se uno solo."""
    if len(membri) < 2: return None
    ruoli = {m["ruolo"] for m in membri}
    tipi = " ".join(m["tipo_soggetto"].upper() for m in membri)
    if ruoli & {"capogruppo", "mandante"} or "ATI" in tipi.split() or "RAGGRUPPAMENT" in tipi: return "raggruppamento"
    if ruoli & {"consorziata", "consorzio"} or "CONSORZIO" in tipi: return "consorzio"
    return "piu_aggiudicatari"

def scorri_aggiudicatari(percorsi):
    trovati = {}
    righe_tenute = 0
    for percorso in percorsi:
        print(f"  {percorso}")
        qui = collections.defaultdict(list)
        with zipfile.ZipFile(percorso) as z:
            nome = [n for n in z.namelist() if n.endswith(".csv")][0]
            with z.open(nome) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"),
                                        delimiter=";", quotechar='"'):
                    c = (r.get("cig") or "").strip()
                    if c in cig and c not in trovati:
                        if "STAZIONE APPALTANTE" in (r.get("tipo_soggetto") or "").upper():
                            continue
                        qui[c].append(r)
        for c, rr in qui.items():
            membri, visti = [], set()
            for r in rr:
                nome_m = (r.get("denominazione") or "").strip()
                cf_m = (r.get("codice_fiscale") or "").strip()
                chiave = cf_m or nome_m.upper()
                if not chiave or chiave in visti:  # stesso soggetto ripetuto (più id di aggiudicazione): una volta
                    continue
                visti.add(chiave)
                membri.append({"nome": nome_m, "cf": cf_m, "ruolo": ruolo_breve(r.get("ruolo")),
                               "tipo_soggetto": (r.get("tipo_soggetto") or "").strip()})
            membri.sort(key=lambda m: ORDINE_RUOLO.get(m["ruolo"], 3))  # stabile: a parità resta l'ordine di ANAC
            trovati[c] = membri
            righe_tenute += len(membri)
    return trovati, righe_tenute

print("lettura aggiudicatari...")
arch_vin = archivi(Z_VIN)
vin, _righe_vin = scorri_aggiudicatari(arch_vin)
print(f"  {len(vin):,} contratti con aggiudicatario, {_righe_vin:,} aggiudicatari distinti per contratto")

def prefettura(r):
    d = (r.get("denominazione_amministrazione_appaltante") or "").upper()
    return "PREFETT" in d or "TERRITORIALE DEL GOVERNO" in d or "TERRITORIALE GOVERNO" in d

# Importi: due correzioni dichiarate in /metodologia, nessuna cifra scritta a mano.
# 1) lotto unico il cui importo è esattamente 100 volte l'importo complessivo della gara (centesimi senza virgola):
#    vale l'importo complessivo, che ANAC pubblica nella stessa riga;
# 2) CIG di script/importi_non_attendibili.csv: importo «n.d.», con la cifra ANAC nella nota.
non_attendibili = {r["cig"] for r in csv.DictReader(open(NON_ATTENDIBILI, encoding="utf-8"))}
def _f(v):
    try: return float(v)
    except (TypeError, ValueError): return None
def euro_testo(x):
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " €"
corretti, resi_nd = [], []
inesistenti_esclusi = []  # (cig, cf) dei soggetti registrati da ANAC come «IMPRESA INESISTENTE»
stazione_esclusa = []  # (cig, nome) dell'amministrazione appaltante elencata tra gli aggiudicatari
for r in righe:
    r.update(agg.get(r["cig"], {"importo_aggiudicazione": "", "ribasso": "",
                                "criterio": "", "n_offerte": ""}))
    r["nota_importo"] = ""
    lotto, gara = _f(r["importo_lotto"]), _f(r["importo_complessivo_gara"])
    if (r["n_lotti_componenti"] or "").strip() == "1" and lotto and gara and abs(lotto - gara * 100) < 0.01:
        r["nota_importo"] = f"ANAC pubblica per il lotto {euro_testo(lotto)}, 100 volte l'importo complessivo della gara: si riporta l'importo complessivo"
        r["importo_lotto"] = r["importo_complessivo_gara"]
        if _f(r["importo_aggiudicazione"]) == lotto: r["importo_aggiudicazione"] = r["importo_complessivo_gara"]
        corretti.append(r["cig"])
    if r["cig"] in non_attendibili:
        r["nota_importo"] = f"ANAC pubblica {euro_testo(lotto)}: cifra non attendibile, senza riscontro nella fonte"
        r["importo_lotto"] = ""
        r["importo_aggiudicazione"] = ""
        resi_nd.append(r["cig"])
if set(resi_nd) != non_attendibili:
    raise SystemExit(f"importi_non_attendibili.csv: CIG non trovati {sorted(non_attendibili - set(resi_nd))}")
print(f"Importi corretti dall'importo complessivo della gara: {len(corretti)} {corretti}; resi n.d.: {len(resi_nd)} {resi_nd}")
for r in righe:
    membri = vin.get(r["cig"], [])
    # l'amministrazione che bandisce il contratto non ne è aggiudicataria: se ANAC la elenca tra gli
    # aggiudicatari (stesso codice fiscale), non si conta (dichiarato in /metodologia)
    _cf_amm = (r["cf_amministrazione_appaltante"] or "").strip()
    _stazione = [m for m in membri if _cf_amm and m["cf"] == _cf_amm]
    if _stazione:
        stazione_esclusa.extend((r["cig"], m["nome"]) for m in _stazione)
        membri = [m for m in membri if m not in _stazione]
    # «IMPRESA INESISTENTE» è il nome con cui ANAC registra un soggetto che non esiste: non si conta
    _inesistenti = [m for m in membri if " ".join((m["nome"] or "").upper().split()) == "IMPRESA INESISTENTE"]
    if _inesistenti:
        inesistenti_esclusi.extend((r["cig"], m["cf"]) for m in _inesistenti)
        membri = [m for m in membri if m not in _inesistenti]
    r["vincitori"] = membri
    r["forma"] = forma(membri)
    # il primo (capogruppo, se c'è) resta in «vincitore» per i campi che ne vogliono uno solo (CSV annuali, feed)
    r["vincitore"] = membri[0]["nome"] if membri else ""
    r["cf_vincitore"] = membri[0]["cf"] if membri else ""
    r["tipo_soggetto"] = membri[0]["tipo_soggetto"] if membri else ""
    r["canale"] = "prefettura" if prefettura(r) else "ente locale"

print(f"Amministrazioni appaltanti elencate come aggiudicatarie dei propri contratti, non contate: {len(stazione_esclusa)} {stazione_esclusa[:10]}")

print(f"Soggetti «IMPRESA INESISTENTE» non contati: {len(inesistenti_esclusi)} in {len({c for c, _ in inesistenti_esclusi})} contratti")

# --- 3. un CSV per anno ------------------------------------------------------
os.makedirs("sito/data", exist_ok=True)
def elenco_vincitori(r):
    return "; ".join(m["nome"] + (f" ({m['ruolo']})" if m["ruolo"] and m["ruolo"] != "singolo" else "") for m in r["vincitori"])

campi = list(righe[0].keys())
for a in ANNI:
    rr = [dict(r, vincitori=elenco_vincitori(r)) for r in righe if r["anno"] == a]
    with open(f"output/accoglienza_{a}_completo.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campi); w.writeheader(); w.writerows(rr)

# --- 4. aggregazione ---------------------------------------------------------
def num(v, lo=None, hi=None):
    try: x = float(v)
    except (TypeError, ValueError): return None
    if lo is not None and x < lo: return None
    if hi is not None and x > hi: return None
    return x

def diretto(r):
    return "AFFIDAMENTO DIRETTO" in (r["tipo_scelta_contraente"] or "")

def modalita(r):
    """Etichetta della procedura nell'elenco dei contratti. «diretto» solo per i contratti che contano nella quota
    (diretto(r)); cottimo fiduciario e affidamento riservato hanno la loro etichetta."""
    t = (r["tipo_scelta_contraente"] or "").upper()
    if diretto(r):
        return "diretto"
    if "COTTIMO FIDUCIARIO" in t:
        return "cottimo"
    if "AFFIDAMENTO RISERVATO" in t:
        return "riservato"
    if "APERTA" in t or "RISTRETTA" in t or "DIALOGO" in t or "CONFRONTO COMPETITIVO" in t or "PROCEDURA DI GARA" in t or "SISTEMA DINAMICO" in t or ("PREVIA PUBBLICAZIONE" in t and "SENZA" not in t) or "PREVIA INDIZIONE" in t or "AVVISI CON CUI SI INDICE" in t:
        return "gara"
    if "NEGOZIATA" in t or "COMPETITIVA CON NEGOZIAZIONE" in t or "PARTE" in t or "ALTRA PROCEDURA" in t:
        return "negoziata"
    return "altro"

PROROGA = re.compile(r"prosecuzion|prorog|rinnov|proseguimento", re.I)

def blocco(rr):
    if not rr: return None
    imp = [x for x in (num(r["importo_lotto"], 0) for r in rr) if x is not None]
    d   = sum(1 for r in rr if diretto(r))
    sotto = [r for r in rr if (num(r["importo_lotto"], 0) or 0) < SOGLIA]
    val = sum(imp) or 1
    val_d = sum(x for r, x in zip(rr, (num(r["importo_lotto"], 0) or 0 for r in rr)) if diretto(r))
    return {
        "affidamenti": len(rr),
        "certi": sum(1 for r in rr if r["confidenza"] == "certa"),
        "diretti": d,
        "quota_diretti": round(d / len(rr) * 100, 1),
        "mod_diretto": sum(1 for r in rr if modalita(r) == "diretto"),
        "mod_negoziata": sum(1 for r in rr if modalita(r) == "negoziata"),
        "mod_gara": sum(1 for r in rr if modalita(r) == "gara"),
        "mod_altro": sum(1 for r in rr if modalita(r) not in ("diretto", "negoziata", "gara")),  # compresi cottimo fiduciario e affidamento riservato
        "quota_diretti_per_importo": round(val_d / val * 100, 1),
        "affidamenti_40k": sum(1 for r in rr if (num(r["importo_lotto"], 0) or 0) >= 40000),
        "sotto_soglia": len(sotto),
        "quota_diretti_sotto_soglia": round(sum(1 for r in sotto if diretto(r)) / len(sotto) * 100, 1) if sotto else None,
        "importo_mediano": round(statistics.median(imp)) if imp else None,
        "prosecuzioni": sum(1 for r in rr if PROROGA.search(r["oggetto_gara"] + r["oggetto_lotto"])),
        "canale_prefettura": sum(1 for r in rr if r["canale"] == "prefettura"),
        "canale_ente_locale": sum(1 for r in rr if r["canale"] == "ente locale"),
        "enti_gestori": len({m["cf"] for r in rr for m in r["vincitori"] if m["cf"]}),
        "copertura_vincitore": round(sum(1 for r in rr if r["cf_vincitore"]) / len(rr) * 100, 1),
        "copertura_esito": round(sum(1 for r in rr if r["importo_aggiudicazione"]) / len(rr) * 100, 1),
    }

def mesi(rr):
    per_m = collections.defaultdict(list)
    for r in rr:
        d = (r.get("data_pubblicazione") or "")[:7]
        if len(d) == 7: per_m[d].append(r)
    out = {}
    for k in sorted(per_m):
        mm = per_m[k]
        imp = [x for x in (num(r["importo_lotto"], 0) for r in mm) if x is not None]
        d = sum(1 for r in mm if diretto(r))
        out[k] = {"affidamenti": len(mm), "diretti": d,
                  "quota_diretti": round(d / len(mm) * 100, 1),
                  "importo_mediano": round(statistics.median(imp)) if imp else None}
    return out

CF_VALIDO = re.compile(r"\d{11}|[A-Za-z0-9]{16}")  # impresa/ente o persona fisica; il resto è testo libero, si conta per nome

CAMPI_CONTRATTO = ("cig", "data", "oggetto", "amministrazione", "ente", "procedura", "diretto",
                   "modalita", "base", "aggiudicato", "durata_gg", "da_accordo", "confidenza")

def contratto(r, oggetto_max=180):
    return {
        "cig": r["cig"],
        "data": r["data_pubblicazione"],
        "oggetto": (r["oggetto_lotto"] or r["oggetto_gara"])[:oggetto_max],
        "amministrazione": r["denominazione_amministrazione_appaltante"],
        "ente": r["vincitore"] or None,
        "procedura": r["tipo_scelta_contraente"],
        "diretto": diretto(r),
        "modalita": modalita(r),
        "base": num(r["importo_lotto"], 0),
        "aggiudicato": num(r["importo_aggiudicazione"], 0),
        "durata_gg": (lambda d: d if d and 25 <= d <= 2000 else None)(num(r["DURATA_PREVISTA"])),
        "da_accordo": bool((r.get("cig_accordo_quadro") or "").strip()),
        "confidenza": r["confidenza"],
        **({"nota_importo": r["nota_importo"]} if r["nota_importo"] else {}),
        **({"forma": r["forma"],
            "vincitori": [{"nome": m["nome"], "cf": m["cf"] or None, "ruolo": m["ruolo"]} for m in r["vincitori"]]}
           if len(r["vincitori"]) > 1 else {}),
    }

def scrivi_csv(percorso, rr, con_provincia=False):
    """CSV scaricabile: gli stessi campi dell'elenco contratti, oggetto per intero, dal più recente."""
    os.makedirs(os.path.dirname(percorso), exist_ok=True)
    elenco = sorted(rr, key=lambda r: (r["data_pubblicazione"] or "", r["cig"]), reverse=True)
    with open(percorso, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow((("provincia",) if con_provincia else ()) + CAMPI_CONTRATTO + ("aggiudicatari", "nota_importo"))
        for r in elenco:
            c = contratto(r, oggetto_max=None)
            riga = [("true" if v else "false") if isinstance(v, bool) else ("" if v is None else v)
                    for v in (c[k] for k in CAMPI_CONTRATTO)]
            w.writerow(([(r["provincia"] or "").strip()] if con_provincia else []) + riga + [elenco_vincitori(r), r["nota_importo"]])

per_prov = collections.defaultdict(list)
for r in righe:
    per_prov[(r["provincia"] or "NON INDICATA").strip()].append(r)

province = []
for p, rr in sorted(per_prov.items()):
    if p == "NON INDICATA": continue
    rr_e = [r for r in rr if r["anno"] in ANNI_ESITO]
    elenco = sorted(rr, key=lambda r: (r["data_pubblicazione"] or ""), reverse=True)
    contratti = [contratto(r) for r in elenco]
    scrivi_csv(f"{OUTDIR_CSV}/provincia/{slug(p)}.csv", rr)

    enti = collections.Counter()
    nomi_cf = collections.defaultdict(collections.Counter)
    for r in rr_e:
        for m in r["vincitori"]:
            if not m["nome"]: continue
            if CF_VALIDO.fullmatch(m["cf"]):
                enti[("cf", m["cf"])] += 1
                nomi_cf[m["cf"]][m["nome"]] += 1
            else:
                enti[("nome", m["nome"])] += 1
    cop  = collections.Counter((r["denominazione_amministrazione_appaltante"], m["nome"])
                               for r in rr_e if diretto(r) for m in r["vincitori"] if m["nome"])
    per_anno_completo = {a: blocco([r for r in rr if r["anno"] == a]) for a in ANNI}
    province.append({
        "provincia": p,
        "totale": blocco(rr),
        "per_anno": per_anno_completo,
        "per_mese": mesi(rr),
        "anni_enti": sorted(ANNI_ESITO),
        "contratti": contratti,
        "top_enti": [{"nome": nomi_cf[k].most_common(1)[0][0] if t == "cf" else k,
                      "cf": k if t == "cf" else None, "affidamenti": v}
                     for (t, k), v in enti.most_common(10)],
        "rapporti_ricorrenti": [{"amministrazione": a, "ente": e, "affidamenti_diretti": v}
                                for (a, e), v in cop.most_common(8) if v >= 3],
    })

# controllo: per ogni anno, province + contratti senza provincia = totale nazionale (tutti i contratti e quelli da 40.000 € in su)
_errori = []
for _a in ANNI:
    for _campo in ("affidamenti", "affidamenti_40k"):
        _prov = sum((p["per_anno"][_a] or {}).get(_campo, 0) for p in province)
        _senza = sum(1 for r in righe if r["anno"] == _a and not (r["provincia"] or "").strip()
                     and (_campo == "affidamenti" or (num(r["importo_lotto"], 0) or 0) >= 40000))
        _tot = sum(1 for r in righe if r["anno"] == _a and (_campo == "affidamenti" or (num(r["importo_lotto"], 0) or 0) >= 40000))
        if _prov + _senza != _tot: _errori.append(f"{_a} {_campo}: province {_prov} + senza provincia {_senza} ≠ totale {_tot}")
if _errori: raise SystemExit("Le province non sommano al totale:\n" + "\n".join(_errori))

dati = {
    "anni": ANNI,
    "fonte": "ANAC - Banca Dati Nazionale dei Contratti Pubblici (CIG, aggiudicazioni, aggiudicatari)",
    "totale": blocco(righe),
    "per_anno": {a: blocco([r for r in righe if r["anno"] == a]) for a in ANNI},
    "per_mese": mesi(righe),
    "serie_anni": [
        {
            "anno": a,
            "affidamenti": len(rr),
            "quota_diretti": round(sum(1 for r in rr if diretto(r)) / len(rr) * 100, 1),
            "affidamenti_40k": len(big),
            "quota_diretti_40k": round(sum(1 for r in big if diretto(r)) / len(big) * 100, 1) if big else None,
            "importo_mediano": round(statistics.median([x for x in (num(r["importo_lotto"], 0) for r in rr) if x is not None])),
            "copertura_esito": round(sum(1 for r in rr if r["importo_aggiudicazione"]) / len(rr) * 100, 1),
        }
        for a in ANNI
        for rr in [[r for r in righe if r["anno"] == a]] if rr
        for big in [[r for r in rr if (num(r["importo_lotto"], 0) or 0) >= 40000]]
    ],
    "senza_provincia": {
        a: {"affidamenti": len(rr), "affidamenti_40k": sum(1 for r in rr if (num(r["importo_lotto"], 0) or 0) >= 40000)}
        for a in ANNI
        for rr in [[r for r in righe if r["anno"] == a and not (r["provincia"] or "").strip()]]
    },
    "anni_esito": sorted(ANNI_ESITO),
    "aggiornato": max(data_archivi(arch_agg), data_archivi(arch_vin)),
    "esclusi_a_mano": len(scartati),
    "piu_aggiudicatari": {
        "contratti": sum(1 for r in righe if len(r["vincitori"]) > 1),
        "raggruppamento": sum(1 for r in righe if r["forma"] == "raggruppamento"),
        "consorzio": sum(1 for r in righe if r["forma"] == "consorzio"),
        "piu_aggiudicatari": sum(1 for r in righe if r["forma"] == "piu_aggiudicatari"),
        "senza_ruolo": sum(1 for r in righe if len(r["vincitori"]) > 1 and any(m["ruolo"] is None for m in r["vincitori"])),
    },
    "stazione_esclusa": len(stazione_esclusa),
    "inesistenti_esclusi": len(inesistenti_esclusi),
    "importi_corretti": {"dal_complessivo": sorted(corretti), "non_attendibili": sorted(resi_nd)},
    "amministrazioni": len({r["cf_amministrazione_appaltante"] for r in righe if r["cf_amministrazione_appaltante"]}),
}

# --- 5. livello lite (tutte le province) + un file di dettaglio per provincia -
os.makedirs(OUTDIR_PROV, exist_ok=True)
province_lite = []
for p in province:
    per_anno_lite = {
        a: ({k: b[k] for k in CAMPI_ANNO_LITE} if b is not None else None)
        for a, b in p["per_anno"].items()
    }
    province_lite.append({
        "provincia": p["provincia"],
        "totale": p["totale"],
        "per_anno": per_anno_lite,
        "anni_enti": p["anni_enti"],
    })
    dettaglio = {
        "per_anno": p["per_anno"],
        "per_mese": p["per_mese"],
        "top_enti": p["top_enti"],
        "rapporti_ricorrenti": p["rapporti_ricorrenti"],
        "contratti": p["contratti"],
    }
    with open(f"{OUTDIR_PROV}/{slug(p['provincia'])}.json", "w", encoding="utf-8") as f:
        json.dump(dettaglio, f, ensure_ascii=False, indent=1)

scrivi_csv(f"{OUTDIR_CSV}/contratti.csv", righe, con_provincia=True)

dati["province"] = province_lite
json.dump(dati, open(OUTJS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# --- 6. enti gestori: una pagina per codice fiscale di 11 cifre (le persone fisiche e i record senza cf restano fuori)
CF_ENTE = re.compile(r"\d{11}")
per_cf = collections.defaultdict(list)    # cf -> righe dei contratti
membro = {}                                # (cf, cig) -> il soggetto in quel contratto
for r in righe:
    for m in r["vincitori"]:
        if m["nome"] and CF_ENTE.fullmatch(m["cf"]) and (m["cf"], r["cig"]) not in membro:
            per_cf[m["cf"]].append(r)
            membro[(m["cf"], r["cig"])] = m

def nome_ente(cf, rr):
    return collections.Counter(membro[(cf, r["cig"])]["nome"] for r in rr).most_common(1)[0][0]

nomi = {cf: nome_ente(cf, rr) for cf, rr in per_cf.items()}
# Gli enti già pubblicati tengono nome e indirizzo (le pagine sono indicizzate); i nuovi prendono uno slug libero.
try:
    gia = {e["cf"]: e for e in json.load(open(OUTENTI, encoding="utf-8"))}
except FileNotFoundError:
    gia = {}
slug_ente = {cf: gia[cf]["slug"] for cf in nomi if cf in gia}
for cf in nomi:
    if cf in gia:
        nomi[cf] = gia[cf]["nome"]
occupati = set(slug_ente.values())
nuovi = [cf for cf in nomi if cf not in slug_ente]
usati = collections.Counter(slug(nomi[cf]) or cf for cf in nuovi)  # omonimi: lo slug porta anche il cf
for cf in nuovi:
    s0 = slug(nomi[cf]) or cf
    slug_ente[cf] = s0 if usati[s0] == 1 and s0 not in occupati else f"{s0}-{cf}"
    occupati.add(slug_ente[cf])

os.makedirs(OUTDIR_ENTI, exist_ok=True)
for vecchio in glob.glob(f"{OUTDIR_ENTI}/*.json"):
    os.remove(vecchio)
indice_enti = []
for cf, rr in per_cf.items():
    elenco = sorted(rr, key=lambda r: (r["data_pubblicazione"] or "", r["cig"]), reverse=True)
    per_anno_e = {}
    for a in sorted({r["anno"] for r in rr}):
        ra = [r for r in rr if r["anno"] == a]
        d = sum(1 for r in ra if diretto(r))
        per_anno_e[a] = {"affidamenti": len(ra), "diretti": d, "quota_diretti": round(d / len(ra) * 100, 1)}
    d_tot = sum(1 for r in rr if diretto(r))
    prov_e = collections.Counter((r["provincia"] or "").strip() for r in rr if (r["provincia"] or "").strip())
    dettaglio_e = {
        "nome": nomi[cf],
        "cf": cf,
        "affidamenti": len(rr),
        "diretti": d_tot,
        "quota_diretti": round(d_tot / len(rr) * 100, 1),
        "per_anno": per_anno_e,
        "province": [{"provincia": k, "affidamenti": v} for k, v in sorted(prov_e.items(), key=lambda kv: (-kv[1], kv[0]))],
        "contratti": [dict(contratto(r), provincia=(r["provincia"] or "").strip() or None,
                           ruolo=membro[(cf, r["cig"])]["ruolo"], altri=len(r["vincitori"]) - 1) for r in elenco],
        "condivisi": sum(1 for r in rr if len(r["vincitori"]) > 1),
    }
    with open(f"{OUTDIR_ENTI}/{slug_ente[cf]}.json", "w", encoding="utf-8") as f:
        json.dump(dettaglio_e, f, ensure_ascii=False, indent=1)
    indice_enti.append({"nome": nomi[cf], "slug": slug_ente[cf], "cf": cf, "affidamenti": len(rr)})
_mancanti = [(r["cig"], m["nome"]) for r in righe for m in r["vincitori"]
             if m["nome"] and CF_ENTE.fullmatch(m["cf"]) and (m["cf"], r["cig"]) not in membro]
_attaccati = sum(len(r["vincitori"]) for r in righe)
if _mancanti or _attaccati + len(stazione_esclusa) + len(inesistenti_esclusi) != _righe_vin:
    raise SystemExit(f"Aggiudicatari persi: {_righe_vin} letti, {_attaccati} attaccati ai contratti, "
                     f"{len(stazione_esclusa)} amministrazioni appaltanti e {len(inesistenti_esclusi)} «impresa inesistente» esclusi; "
                     f"senza pagina ente: {_mancanti[:5]}")
indice_enti.sort(key=lambda e: (-e["affidamenti"], e["nome"]))
json.dump(indice_enti, open(OUTENTI, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"enti: {len(indice_enti)}  ->  {OUTENTI}, {OUTDIR_ENTI}/")

for a in ANNI:
    b = dati["per_anno"][a]
    if not b: continue
    print(f"{a}: {b['affidamenti']:5,} affidamenti · {b['quota_diretti']:5.1f}% affidamento diretto "
          f"· mediana {b['importo_mediano'] or 0:>9,} EUR · esiti noti {b['copertura_esito']:5.1f}%")
print(f"\nprovince: {len(province)}  ->  {OUTJS}")
_pa = dati["piu_aggiudicatari"]
print(f"contratti con più aggiudicatari: {_pa['contratti']:,} (raggruppamenti {_pa['raggruppamento']:,}, "
      f"consorzi {_pa['consorzio']:,}, più aggiudicatari distinti {_pa['piu_aggiudicatari']:,}; "
      f"con almeno un ruolo non indicato {_pa['senza_ruolo']:,})")
