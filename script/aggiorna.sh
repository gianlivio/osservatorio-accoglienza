#!/bin/sh
# Aggiornamento mensile dell'Osservatorio Accoglienza, da lanciare sul Mac di Livio:
#   cd ~/osservatorio && sh script/aggiorna.sh
# Fa tutto in ordine e si ferma al primo errore:
#   1. git pull (il codice cambia anche da altre sessioni: senza, la build userebbe codice vecchio);
#   2. scarica in dati-grezzi/ solo i file mancanti (aggiornamenti mensili di aggiudicazioni e
#      aggiudicatari degli ultimi 12 mesi, file CIG mensili dell'anno in corso e del precedente non
#      ancora estratti in output/), provando gli indirizzi diretti: il catalogo ANAC respinge curl;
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
# Il catalogo (API) di ANAC respinge le richieste che non vengono da un browser; i file invece
# si scaricano con curl dall'indirizzo diretto, che ha nomi prevedibili. Si provano quindi i mesi
# mancanti: un file non ancora pubblicato risponde con un errore e viene saltato.
BASE="https://dati.anticorruzione.it/opendata/download/dataset"
ANNO=$(date +%Y); MESE=$(date +%m)
scarica() {  # url destinazione -> 0 se scaricato e integro, 1 se non pubblicato
  if curl -sfL --retry 3 -o "$2.parziale" "$1" && unzip -tq "$2.parziale" >/dev/null 2>&1; then
    mv "$2.parziale" "$2"; echo "   scaricato $(basename "$2")"; return 0
  fi
  rm -f "$2.parziale"; return 1
}
# aggiornamenti mensili di aggiudicazioni e aggiudicatari: dai 12 mesi precedenti a oggi
for D in aggiudicazioni aggiudicatari; do
  for k in 12 11 10 9 8 7 6 5 4 3 2 1 0; do
    AM=$(python3 -c "import datetime as d;t=d.date.today().replace(day=1);m=t.month-1-$k;print(f'{t.year+m//12}{m%12+1:02d}')")
    F="dati-grezzi/${AM}01-${D}_csv.zip"
    [ -f "$F" ] && continue
    scarica "$BASE/$D/filesystem/${AM}01-${D}_csv.zip" "$F" || true
  done
done
# file CIG mensili dell'anno precedente e di quello in corso non ancora estratti in output/
NUOVI_CIG=""
for A in $((ANNO - 1)) $ANNO; do
  for M in 01 02 03 04 05 06 07 08 09 10 11 12; do
    [ "$A" = "$ANNO" ] && [ "$(expr "$M" + 0)" -gt "$(expr "$MESE" + 0)" ] && break
    [ -f "output/accoglienza_${A}_${M}.csv" ] && continue
    Z="dati-grezzi/cig_csv_${A}_${M}.zip"
    if [ -f "$Z" ] || scarica "$BASE/cig-${A}/filesystem/cig_csv_${A}_${M}.zip" "$Z"; then
      NUOVI_CIG="$NUOVI_CIG $Z"
    else
      echo "   CIG ${A}-${M}: non ancora pubblicato"; break
    fi
  done
done
echo "   (i file completi di aggiudicazioni e aggiudicatari non si riscaricano da soli: ANAC li rifà una volta l'anno, a gennaio)"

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
