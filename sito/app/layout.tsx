import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";
import { Analytics } from "@vercel/analytics/next";
import { anni } from "@/lib/dati";
import Comparsa from "@/app/Comparsa";

export const metadata: Metadata = {
  metadataBase: new URL("https://osservatorioaccoglienza.org"),
  alternates: { canonical: "./" },
  title: "Osservatorio Accoglienza",
  description:
    "Come lo Stato italiano compra l'accoglienza dei migranti: contratti, importi ed enti gestori, provincia per provincia.",
  openGraph: {
    title: "Osservatorio Accoglienza",
    description:
      "Come lo Stato italiano compra l'accoglienza dei migranti: contratti, importi ed enti gestori, provincia per provincia.",
    type: "website",
    locale: "it_IT",
    images: [{ url: "/og.png", width: 1200, height: 630, alt: "Osservatorio Accoglienza" }],
  },
  twitter: {
    card: "summary_large_image",
    title: "Osservatorio Accoglienza",
    images: ["/og.png"],
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="it">
      <body>
        <a href="#contenuto" className="salta">Salta al contenuto</a>
        <div className="guscio">
          <header className="testata">
            <Link href="/" className="marchio">Osservatorio Accoglienza</Link>
            <span className="meta"><Link href="/che-cose">Che cos&apos;è</Link> · <Link href="/quanto-costa">Quanto costa</Link> · <Link href="/dieci-anni">Leggi e numeri</Link> · <Link href="/paesi">Da dove arrivano</Link> · <Link href="/minori">Minori</Link> · <Link href="/metodologia">Metodologia</Link> </span>
          </header>
          {children}
          <footer className="pie">
            Dati dell&apos;Autorità Nazionale Anticorruzione, la banca dati pubblica di tutti
            i contratti della pubblica amministrazione italiana.<br />
            I contratti sono selezionati automaticamente e l&apos;elenco è approssimato:
            qualcosa entra per errore, qualcosa manca. Gli importi non vanno sommati.<br />
            Codice e metodo su github.com/gianlivio/osservatorio-accoglienza<br />
            Scrivi alla redazione: <a href="mailto:redazione@osservatorioaccoglienza.org">redazione@osservatorioaccoglienza.org</a><br />
            Un progetto di <a href="https://gianlivioiemolo.com" target="_blank" rel="noopener">Gianlivio Iemolo</a>
          </footer>
        </div>
        <Comparsa />
        <Analytics />
      </body>
    </html>
  );
}
