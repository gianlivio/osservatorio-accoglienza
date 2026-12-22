import Link from "next/link";
import IndicePagina from "@/app/IndicePagina";
import ContinuaALeggere from "@/app/ContinuaALeggere";
import Intestazione from "@/app/Intestazione";
import { notFound } from "next/navigation";
import JsonLd from "@/app/JsonLd";
import { slug as mkSlug, euro, nItal, nomeProvincia, totale, pct, etichettaRuolo, etichettaForma } from "@/lib/dati";
import { enti, trovaEnte, caricaEnte, slugEnteDaCf, type EnteDettaglio } from "@/lib/enti";
import { breadcrumb } from "@/lib/jsonld";
import { metadatiPagina } from "@/lib/metadati";
import { nomeEnte } from "@/lib/nomi";

export function generateStaticParams() {
  return enti.map((e) => ({ slug: e.slug }));
}
export const dynamicParams = false;

// oltre questo numero di aggiudicatari l'elenco completo sta solo nella pagina della provincia:
// ripeterlo in ogni pagina ente moltiplicava il peso delle pagine (Fast Origin Transfer di Vercel)
const MAX_ELENCO = 10;

const periodo = (d: EnteDettaglio) => {
  const anni = Object.keys(d.per_anno);
  return anni.length > 1 ? `${anni[0]}–${anni[anni.length - 1]}` : anni[0];
};

function descrizione(d: EnteDettaglio) {
  const anni = Object.keys(d.per_anno);
  const quando = anni.length > 1 ? `dal ${anni[0]} al ${anni[anni.length - 1]}` : `nel ${anni[0]}`;
  const dove = d.province.length === 0 ? ""
    : d.province.length === 1 ? ` in provincia di ${nomeProvincia(d.province[0].provincia)}`
    : ` in ${d.province.length} province`;
  const n = `${nItal(d.affidamenti)} ${d.affidamenti === 1 ? "contratto" : "contratti"}`;
  return `${n} ${quando}${dove}, ${nItal(d.diretti)} con affidamento diretto. Importi e uffici che hanno assegnato, da dati ANAC.`;
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const e = trovaEnte(slug);
  if (!e) return { title: "Pagina non trovata · Osservatorio Accoglienza", robots: { index: false, follow: true } };
  const d = await caricaEnte(slug);
  return metadatiPagina(`${nomeEnte(e.nome)}: contratti per l'accoglienza dei migranti · Osservatorio Accoglienza`, descrizione(d));
}

export default async function Ente({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const e = trovaEnte(slug);
  if (!e) notFound();
  const d = await caricaEnte(slug);

  return (
    <main id="contenuto" tabIndex={-1}>
      <JsonLd dati={breadcrumb([{ nome: nomeEnte(e.nome), percorso: `/ente/${slug}` }])} />
      <Intestazione ritorno="tutte le province">Ente gestore · {periodo(d)}</Intestazione>
      <h1 className="tesi">{nomeEnte(e.nome)}</h1>
      <p className="sommario">
        L&apos;aggiudicatario è noto per il {pct(totale.copertura_vincitore)} dei
        contratti dell&apos;archivio: questo elenco comprende solo quelli.
        {!!d.condivisi && <>{" "}{d.condivisi === 1 ? "Uno dei suoi contratti è stato assegnato" : `${nItal(d.condivisi)} dei suoi contratti sono stati assegnati`} insieme
        ad altri soggetti (in raggruppamento, in consorzio o tra più vincitori di un accordo quadro): per questi l&apos;importo
        indicato è quello dell&apos;intero contratto, perché ANAC non pubblica la quota di ciascuno.</>}
      </p>

      <IndicePagina voci={[{id:"totale",titolo:"Totale"},{id:"anno-per-anno",titolo:"Anno per anno"},...(d.province.length > 0 ? [{id:"province",titolo:"Province"}] : []),{id:"contratti",titolo:"I contratti, uno per uno"},{id:"continua",titolo:"Continua a leggere"}]} />

      <section className="sezione" id="totale">
        <h2 className="titolo-sezione">Totale</h2>
        <div className="cifre">
          <div className="cifra"><b>{nItal(d.affidamenti)}</b><span>contratti firmati</span></div>
          <div className="cifra"><b>{nItal(d.diretti)}</b><span>assegnati con affidamento diretto ({pct(d.quota_diretti)})</span></div>
          <div className="cifra"><b>{d.province.length}</b><span>{d.province.length === 1 ? "provincia" : "province"}</span></div>
        </div>
      </section>

      <section className="sezione" id="anno-per-anno">
        <h2 className="titolo-sezione">Anno per anno</h2>
        <table className="tabella">
          <caption className="sr-only">Contratti e quota di affidamento diretto dell&apos;ente, anno per anno</caption>
          <thead><tr><th>Anno</th><th className="num">Contratti</th><th className="num">Affidamento diretto</th></tr></thead>
          <tbody>{Object.entries(d.per_anno).map(([a, b]) => (
            <tr key={a}><td>{a}</td><td className="num">{nItal(b.affidamenti)}</td><td className="num">{pct(b.quota_diretti)}</td></tr>
          ))}</tbody>
        </table>
      </section>

      {d.province.length > 0 && (
        <section className="sezione" id="province">
          <h2 className="titolo-sezione">Province</h2>
          <p>
            {d.province.map((p, i) => (
              <span key={p.provincia}>
                {i > 0 && " · "}
                <Link href={`/provincia/${mkSlug(p.provincia)}`} prefetch={false} className="link-interno">{nomeProvincia(p.provincia)}</Link>
                {" "}({nItal(p.affidamenti)})
              </span>
            ))}
          </p>
        </section>
      )}

      <section className="sezione" id="contratti">
        <h2 className="titolo-sezione">I contratti, uno per uno</h2>
        <p className="nota-tabella">In ordine dal più recente.</p>
        <ul className="contratti">
          {d.contratti.map((c, i) => (
            <li key={c.cig + "-" + i} className="contratto">
              <div className="riga-alta"><span className="data-c">{c.data}</span></div>
              <p className="oggetto">{c.oggetto}</p>
              <dl className="dettagli">
                {c.provincia && (
                  <div><dt>Provincia</dt><dd>
                    <Link href={`/provincia/${mkSlug(c.provincia)}`} prefetch={false} className="link-interno">{nomeProvincia(c.provincia)}</Link>
                  </dd></div>
                )}
                <div><dt>Ufficio</dt><dd>{c.amministrazione}</dd></div>
                {c.vincitori && c.vincitori.length > MAX_ELENCO && (() => {
                  const capo = c.vincitori.find((v) => v.ruolo === "capogruppo");
                  const sc = capo?.cf ? slugEnteDaCf.get(capo.cf) : undefined;
                  return (
                    <div className="vincitori"><dt>Insieme ad altri</dt><dd>
                      {etichettaRuolo(c.ruolo ?? null) ? `${etichettaRuolo(c.ruolo ?? null)} in un ` : ""}{etichettaForma(c.forma, c.vincitori.length)}
                      {capo && sc !== slug && <>; capogruppo: {sc ? <Link href={`/ente/${sc}`} prefetch={false} className="link-interno">{capo.nome}</Link> : capo.nome}</>}
                      {capo && sc !== slug && capo.nome.endsWith(".") ? "" : "."}
                      {c.provincia && <>{" "}Elenco completo nella pagina di{" "}
                        <Link href={`/provincia/${mkSlug(c.provincia)}`} prefetch={false} className="link-interno">{nomeProvincia(c.provincia)}</Link>, con il codice gara.</>}
                    </dd></div>
                  );
                })()}
                {c.vincitori && c.vincitori.length > 1 && c.vincitori.length <= MAX_ELENCO && (
                  <div className="vincitori"><dt>Insieme ad altri</dt><dd>
                    <details>
                      <summary>{etichettaRuolo(c.ruolo ?? null) ? `${etichettaRuolo(c.ruolo ?? null)} in un ` : ""}{etichettaForma(c.forma, c.vincitori.length)}</summary>
                      <ul>
                        {c.vincitori.map((v, j) => {
                          const s = v.cf ? slugEnteDaCf.get(v.cf) : undefined;
                          const r = etichettaRuolo(v.ruolo);
                          return (
                            <li key={j}>
                              {s && s !== slug ? <Link href={`/ente/${s}`} prefetch={false} className="link-interno">{v.nome}</Link> : v.nome}
                              {r && <span className="ruolo"> · {r}</span>}
                            </li>
                          );
                        })}
                      </ul>
                    </details>
                  </dd></div>
                )}
                <div><dt>Importo a bando</dt><dd>{euro(c.base)}{!!c.altri && <span className="ruolo"> · intero contratto</span>}</dd></div>
                {c.aggiudicato !== null && <div><dt>Importo assegnato</dt><dd>{euro(c.aggiudicato)}{!!c.altri && <span className="ruolo"> · intero contratto</span>}</dd></div>}
                {c.nota_importo && <div className="nota-importo"><dt>Nota sull&apos;importo</dt><dd>{c.nota_importo} (<a href="/metodologia#importi">metodologia</a>)</dd></div>}
                <div><dt>Procedura</dt><dd>{c.procedura.toLowerCase()}</dd></div>
                <div><dt>Codice gara</dt><dd className="mono">{c.cig}</dd></div>
              </dl>
            </li>
          ))}
        </ul>
      </section>
      <ContinuaALeggere pagine={["/quanto-costa", "/dieci-anni", "/metodologia"]} />
    </main>
  );
}
