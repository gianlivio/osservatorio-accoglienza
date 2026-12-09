import Link from "next/link";
import Intestazione from "@/app/Intestazione";
import Ricerca from "@/app/Ricerca";

export const metadata = {
  title: "Pagina non trovata · Osservatorio Accoglienza",
  robots: { index: false, follow: true },
};

export default function NonTrovata() {
  return (
    <main id="contenuto" tabIndex={-1}>
      <Intestazione ritorno="pagina iniziale">Errore 404</Intestazione>
      <h1 className="tesi">Pagina non trovata.</h1>
      <p className="sommario">
        L&apos;indirizzo non corrisponde a nessuna pagina dell&apos;archivio. Si può cercare una
        provincia o un ente qui sotto, oppure tornare alla{" "}
        <Link href="/" className="link-interno">pagina iniziale</Link>.
      </p>
      <section className="sezione sezione-ricerca">
        <Ricerca />
      </section>
    </main>
  );
}
