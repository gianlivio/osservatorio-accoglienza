#!/bin/sh
# Aggiornamento mensile dell'Osservatorio Accoglienza, da lanciare sul Mac di Livio:
#   cd ~/osservatorio && sh script/aggiorna.sh
# Fa tutto in ordine e si ferma al primo errore:
#   1. git pull (il codice cambia anche da altre sessioni: senza, la build userebbe codice vecchio);
#   2. chiede al catalogo ANAC quali file esistono e scarica in dati-grezzi/ solo quelli mancanti
#      (aggiornamenti mensili di aggiudicazioni e aggiudicatari, file completi se ANAC li ha rifatti,
#      file CIG mensili dell'anno in corso e del precedente non ancora estratti in output/);
#   3. controlla che ogni zip scaricato sia integro;
#   4. estrae i nuovi mesi CIG con script/estrai2.py;
#   5. rigenera i dati (script/costruisci.py);
#   6. build del sito con il controllo del peso delle pagine (sito/controlla-peso.mjs);
#   7. un commit con i soli dati e git push (Vercel pubblica da solo).
# ANAC blocca i download dai server: per questo gira sul Mac e non su GitHub Actions.
set -eu
export PATH="/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin:$PATH"
cd "$(dirname "$0")/.."

echo "== 1. Codice aggiornato da GitHub"
if [ -n "$(git status --porcelain -- script sito/app sito/lib sito/package.json)" ]; then
  echo "Ci sono modifiche al codice non salvate su questo Mac: risolvile prima (git status)."; exit 1
fi
git pull --rebase

echo "== 2. File ANAC da scaricare"
LISTA=$(mktemp)
python3 - "$LISTA" <<'PY'
import json, os, sys, subprocess, datetime
API = "https://dati.anticorruzione.it/opendata/api/3/action/package_show?id="
def risorse(ds):
    # curl e non urllib: dal Mac curl passa, Python viene respinto (certificati o filtro del sito ANAC)
    p = subprocess.run(["curl", "-sL", "--retry", "3", "--max-time", "90", API + ds],
                       capture_output=True, text=True)
    try:
        d = json.loads(p.stdout)
    except ValueError:
        print(f"   risposta non leggibile dal catalogo per {ds} (curl {p.returncode}): {p.stdout[:200]!r}")
        return None
    return d["result"]["resources"] if d.get("success") else "assente"
righe = []
for ds in ("aggiudicazioni", "aggiudicatari"):
    rr = risorse(ds)
    if rr is None or rr == "assente":
        sys.exit(f"Catalogo ANAC non raggiungibile per {ds}: riprova più tardi.")
    for r in rr:
        nome = r["url"].rsplit("/", 1)[-1]
        if not nome.endswith("_csv.zip"):
            continue
        locale = os.path.join("dati-grezzi", nome)
        completo = not nome[:1].isdigit()
        if completo:
            # il file completo si riscarica solo se ANAC l'ha rifatto (dimensione diversa)
            if os.path.exists(locale) and str(os.path.getsize(locale)) == str(r.get("size")):
                continue
            if os.path.exists(locale):
                print(f"   ANAC ha rifatto il file completo {nome}: lo riscarico")
        elif os.path.exists(locale):
            continue
        righe.append(f"{r['url']}\t{locale}\t-")
anno = datetime.date.today().year
for a in (anno - 1, anno):
    rr = risorse(f"cig-{a}")
    if rr == "assente":
        print(f"   archivio CIG {a}: non ancora pubblicato da ANAC")
        continue
    if rr is None:
        sys.exit(f"Catalogo ANAC non raggiungibile per cig-{a}: riprova più tardi.")
    for r in rr:
        nome = r["url"].rsplit("/", 1)[-1]          # cig_csv_AAAA_MM.zip
        if not (nome.startswith("cig_csv_") and nome.endswith(".zip")):
            continue
        mm = nome[-6:-4]
        if os.path.exists(f"output/accoglienza_{a}_{mm}.csv"):
            continue
        righe.append(f"{r['url']}\tdati-grezzi/{nome}\tcig_{a}_{mm}")
open(sys.argv[1], "w").write("\n".join(righe) + ("\n" if righe else ""))
print(f"   file da scaricare: {len(righe)}")
PY

NUOVI_CIG=""
while IFS="$(printf '\t')" read -r URL DEST CIG; do
  [ -n "$URL" ] || continue
  echo "   scarico $(basename "$DEST")"
  curl -fL --retry 5 -C - -o "$DEST" "$URL"
  unzip -tq "$DEST" >/dev/null || { echo "Zip non integro: $DEST (cancellalo e rilancia)"; exit 1; }
  [ "$CIG" = "-" ] || NUOVI_CIG="$NUOVI_CIG $DEST"
done < "$LISTA"
rm -f "$LISTA"

echo "== 3. Nuovi mesi CIG"
for Z in $NUOVI_CIG; do
  B=$(basename "$Z" .zip)                         # cig_csv_AAAA_MM
  A=$(echo "$B" | cut -d_ -f3); M=$(echo "$B" | cut -d_ -f4)
  unzip -o -q "$Z" -d dati-grezzi/
  python3 script/estrai2.py "dati-grezzi/$B.csv"
  mv "accoglienza_${A}_${M}.csv" output/
  rm -f "dati-grezzi/$B.csv"
  echo "   estratto ${A}-${M}"
done
[ -n "$NUOVI_CIG" ] || echo "   nessun mese CIG nuovo"

echo "== 4. Rigenerazione dei dati"
python3 script/costruisci.py

echo "== 5. Build e controllo del peso"
(cd sito && npm install --no-audit --no-fund --silent && npm run build)

echo "== 6. Commit e pubblicazione"
git add output sito/data sito/public/dati
if git diff --cached --quiet; then
  echo "Nessun dato nuovo: niente da pubblicare. Chiudi la issue del mese."
  exit 0
fi
git commit -q -m "Dati ANAC aggiornati al $(date +%Y-%m-%d)"
git push
echo "Fatto: Vercel pubblica in qualche minuto. Incolla questo output a Claude per il controllo in produzione."
