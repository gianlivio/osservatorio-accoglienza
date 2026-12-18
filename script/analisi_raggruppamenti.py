#!/usr/bin/env python3
"""Analisi di sola lettura: quanti contratti dell'archivio hanno più di un aggiudicatario
(raggruppamenti temporanei, consorzi) nel dataset ANAC aggiudicatari, e chi mostra oggi il sito.

Non modifica nessun file. Si lancia dalla radice del repo:
    python3 script/analisi_raggruppamenti.py
Legge gli estratti in output/ e gli archivi in dati-grezzi/ come costruisci.py.
"""
import csv, glob, io, os, zipfile, collections

csv.field_size_limit(10_000_000)
Z_VIN = "dati-grezzi/aggiudicatari_csv.zip"

# --- contratti dell'archivio, come in costruisci.py -------------------------
esclusi = {r["cig"] for r in csv.DictReader(open("script/esclusi.csv", encoding="utf-8"))}
contratti = {}
for f in sorted(glob.glob("output/accoglienza_*_[01]*.csv")):
    if "_completo" in f:
        continue
    for r in csv.DictReader(open(f, encoding="utf-8")):
        c = r["cig"]
        if c in esclusi or c in contratti:
            continue
        try:
            imp = float(r.get("importo_lotto") or 0)
        except ValueError:
            imp = 0.0
        contratti[c] = {"anno": os.path.basename(f)[12:16], "importo": imp,
                        "oggetto": (r.get("oggetto_lotto") or r.get("oggetto_gara") or "")[:70]}
print(f"contratti nell'archivio: {len(contratti):,}")

# --- archivi aggiudicatari, dal più recente (stessa logica di costruisci.py) --
def data_zip(p):
    with zipfile.ZipFile(p) as z:
        return "%04d%02d%02d" % z.infolist()[0].date_time[:3]

cartella, nome = os.path.split(Z_VIN)
d_completo = data_zip(Z_VIN)
archivi = sorted([f for f in glob.glob(os.path.join(cartella, f"2*-{nome}"))
                  if os.path.basename(f)[:8] > d_completo], reverse=True) + [Z_VIN]

# righe per CIG, prese dal primo archivio (il più recente) che contiene quel CIG
righe = {}
intestazione = None
for p in archivi:
    trovati_qui = collections.defaultdict(list)
    with zipfile.ZipFile(p) as z:
        nomecsv = [n for n in z.namelist() if n.endswith(".csv")][0]
        with z.open(nomecsv) as f:
            lettore = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8", errors="replace"),
                                     delimiter=";", quotechar='"')
            if intestazione is None:
                intestazione = lettore.fieldnames
            for r in lettore:
                c = (r.get("cig") or "").strip()
                if c in contratti and c not in righe:
                    trovati_qui[c].append({k: (v or "").strip() for k, v in r.items() if k})
    righe.update(trovati_qui)

print(f"\ncolonne del file aggiudicatari: {intestazione}")
col_ruolo = next((k for k in intestazione if "ruolo" in k.lower()), None)
col_id = next((k for k in intestazione if k.lower().startswith("id_aggiudicazione")), None)
print(f"colonna ruolo: {col_ruolo} | colonna id aggiudicazione: {col_id}")

def stazione(r):
    return "STAZIONE APPALTANTE" in r.get("tipo_soggetto", "").upper()

# --- conteggi ---------------------------------------------------------------
n_sogg = collections.Counter()
tipi = collections.Counter()
ruoli = collections.Counter()
multi = []
for c, rr in righe.items():
    soggetti = [r for r in rr if not stazione(r)]
    for r in soggetti:
        tipi[r.get("tipo_soggetto", "")] += 1
        if col_ruolo:
            ruoli[r.get(col_ruolo, "")] += 1
    cf_distinti = {r.get("codice_fiscale") or r.get("denominazione") for r in soggetti}
    n = len(cf_distinti)
    n_sogg["0" if n == 0 else "1" if n == 1 else "2" if n == 2 else "3+"] += 1
    if n > 1:
        multi.append((c, soggetti))

senza = len(contratti) - len(righe)
print(f"\ncontratti senza nessuna riga negli aggiudicatari: {senza:,}")
print("contratti per numero di aggiudicatari distinti:", dict(n_sogg))
print("\ntipo_soggetto (righe dei nostri contratti):")
for k, v in tipi.most_common(12):
    print(f"  {v:6,}  {k or '(vuoto)'}")
if col_ruolo:
    print(f"\n{col_ruolo} (righe dei nostri contratti):")
    for k, v in ruoli.most_common(12):
        print(f"  {v:6,}  {k or '(vuoto)'}")

# --- effetto sul sito -------------------------------------------------------
imp_tot = sum(x["importo"] for x in contratti.values())
imp_multi = sum(contratti[c]["importo"] for c, _ in multi)
print(f"\ncontratti con più aggiudicatari: {len(multi):,} su {len(contratti):,} "
      f"({100*len(multi)/max(1,len(contratti)):.1f}%), importo {imp_multi:,.0f} € su {imp_tot:,.0f} € "
      f"({100*imp_multi/max(1,imp_tot):.1f}%)")
per_anno = collections.Counter(contratti[c]["anno"] for c, _ in multi)
print("per anno:", dict(sorted(per_anno.items())))

if col_ruolo:
    primo_non_mandatario = sum(1 for _, s in multi if "MANDATAR" not in s[0].get(col_ruolo, "").upper())
    print(f"contratti con più aggiudicatari in cui il soggetto mostrato oggi (prima riga) non è la mandataria: "
          f"{primo_non_mandatario:,}")

if col_id:
    piu_id = sum(1 for c, rr in righe.items() if len({r.get(col_id) for r in rr if not stazione(r)}) > 1)
    print(f"contratti con più id di aggiudicazione (aggiudicazioni ripetute o lotti): {piu_id:,}")

# enti con codice fiscale di 11 cifre che oggi non compaiono perché non sono in prima riga
mostrati = set()
nascosti = collections.Counter()
for c, rr in righe.items():
    s = [r for r in rr if not stazione(r)]
    if s:
        mostrati.add(s[0].get("codice_fiscale", ""))
for c, s in multi:
    for r in s[1:]:
        cf = r.get("codice_fiscale", "")
        if len(cf) == 11 and cf.isdigit() and cf not in mostrati:
            nascosti[cf] += 1
print(f"enti (CF di 11 cifre) che compaiono solo come membri non mostrati: {len(nascosti):,}")

# --- esempi -----------------------------------------------------------------
print("\nesempi (i 10 contratti più grandi con più aggiudicatari):")
for c, s in sorted(multi, key=lambda x: -contratti[x[0]]["importo"])[:10]:
    x = contratti[c]
    print(f"\n  {c} · {x['anno']} · {x['importo']:,.0f} € · {x['oggetto']}")
    for i, r in enumerate(s):
        segno = "→" if i == 0 else " "
        ruolo = r.get(col_ruolo, "") if col_ruolo else ""
        print(f"    {segno} {r.get('denominazione','')[:55]:55} {r.get('codice_fiscale',''):16} {ruolo}")
print("\n(→ = il soggetto che il sito mostra oggi)")
