# Osservatorio Accoglienza

**osservatorioaccoglienza.org**

Archivio dei contratti pubblici per i servizi di accoglienza a migranti e richiedenti
asilo in Italia, ricostruito dai dati aperti dell'Autorità Nazionale Anticorruzione.

Provincia per provincia: quanti contratti, con quale procedura, di quale importo,
verso quali enti gestori, dal 2015 all'ultimo anno pubblicato da ANAC.

## Perché

I dati esistono ma sono dispersi su tre dataset diversi, senza una categoria che
identifichi l'accoglienza. Ricostruire il quadro di una singola provincia richiede
oggi settimane di lavoro manuale. Questo archivio lo rende una pagina.

## Cosa c'è nel sito

- [Province ed enti](https://osservatorioaccoglienza.org): per ogni provincia e per ogni ente gestore i contratti, le procedure, gli importi, anno per anno.
- [Quanto costa](https://osservatorioaccoglienza.org/quanto-costa): il costo giornaliero per ospite nei centri di accoglienza straordinaria, per provincia e per tipo di centro (dati Centri d'Italia).
- [Leggi e numeri](https://osservatorioaccoglienza.org/dieci-anni): le leggi sull'accoglienza dal 2015 accanto ai contratti e alle presenze nei centri.
- [Da dove arrivano](https://osservatorioaccoglienza.org/paesi): richiedenti asilo ed esiti delle domande per paese di cittadinanza (Eurostat), con i conflitti armati (UCDP).
- [Minori](https://osservatorioaccoglienza.org/minori): minori stranieri non accompagnati presenti in Italia, per regione e cittadinanza (Ministero del Lavoro).
- [Metodologia](https://osservatorioaccoglienza.org/metodologia): fonti, criteri di selezione, limiti.

## Fonti

Dataset aperti ANAC — Banca Dati Nazionale dei Contratti Pubblici:
CIG (per anno), aggiudicazioni, aggiudicatari. Uniti tramite il codice CIG.
Per i centri Centri d'Italia (ActionAid e Openpolis), per i minori i rapporti del
Ministero del Lavoro, per i paesi Eurostat e UCDP: l'elenco completo è in `/metodologia`.

## Come funziona

    script/estrai2.py      filtra le gare di accoglienza da un file CIG mensile
    script/costruisci.py   unisce aggiudicazioni e aggiudicatari, aggrega, produce il JSON
    sito/                  applicazione Next.js che legge sito/data/province-lite.json e sito/data/provincia/

I dati grezzi non sono versionati: si scaricano da
`dati.anticorruzione.it/opendata/download/dataset/cig-ANNO/filesystem/cig_csv_ANNO_MM.zip`

## Limiti noti

Il perimetro è ricostruito per codice CPV e ricerca testuale: produce sia falsi
positivi sia esclusioni, e viene corretto nel tempo. L'archivio conta i contratti
pubblicati in un anno, non l'accoglienza attiva: i contratti pluriennali compaiono solo
nell'anno di stipula. Gli importi non vanno sommati, perché gli accordi quadro
riportano un tetto di spesa pluriennale. L'aggiudicatario non è comunicato per una
quota dei contratti. Le comunicazioni ad ANAC possono arrivare con mesi o anni di
ritardo, quindi gli anni recenti sono destinati a crescere.

La pagina `/metodologia` del sito riporta questi limiti per esteso.

## Licenza

Codice: MIT ([LICENSE](LICENSE)), riferito al codice. Dati derivati: CC BY-SA 4.0, la stessa licenza della fonte.
