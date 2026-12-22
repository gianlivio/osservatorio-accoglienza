// Dopo `next build`: ferma la build (e quindi il deploy) se le pagine generate pesano troppo.
// Ogni pagina non in cache servita da Vercel consuma Fast Origin Transfer in proporzione al peso;
// il 18 dicembre 2026 le pagine ente erano passate da 66 a 365 MB senza che nessun controllo lo segnalasse.
// Le soglie si alzano solo dopo aver misurato e deciso, con il motivo nel commit.
import { readdirSync, statSync } from "node:fs";
import { join } from "node:path";

const MAX_PAGINA = 1_000_000;      // byte di HTML per una singola pagina (22/12/2026: massimo 807 KB, Medihospes)
const MAX_TOTALE = 220_000_000;    // byte di HTML di tutte le pagine (22/12/2026: 174 MB)
const radice = ".next/server/app";

let totale = 0, n = 0;
const troppo = [];
function scorri(dir) {
  for (const nome of readdirSync(dir)) {
    const p = join(dir, nome);
    const s = statSync(p);
    if (s.isDirectory()) scorri(p);
    else if (nome.endsWith(".html") || nome.endsWith(".body")) {
      n++; totale += s.size;
      if (s.size > MAX_PAGINA) troppo.push(`${p.slice(radice.length)} ${Math.round(s.size / 1000)} KB`);
    }
  }
}
scorri(radice);
console.log(`Peso delle pagine: ${n} pagine HTML, ${Math.round(totale / 1e6)} MB (tetto ${MAX_TOTALE / 1e6} MB, ${MAX_PAGINA / 1000} KB per pagina)`);
// Sulla build di Vercel le pagine prerenderizzate non stanno qui come .html (22/12/2026: 0 trovate):
// il controllo vale sulle build locali (Mac di Livio, sessioni di Claude) e non blocca il deploy.
if (n === 0) { console.warn(`Controllo del peso saltato: nessuna pagina .html o .body in ${radice}`); process.exit(0); }
if (troppo.length || totale > MAX_TOTALE) {
  if (troppo.length) console.error("Pagine oltre il limite:\n  " + troppo.join("\n  "));
  if (totale > MAX_TOTALE) console.error(`Peso totale oltre il tetto: ${Math.round(totale / 1e6)} MB`);
  console.error("Build fermata: misurare l'effetto sul Fast Origin Transfer di Vercel prima di alzare le soglie.");
  process.exit(1);
}
