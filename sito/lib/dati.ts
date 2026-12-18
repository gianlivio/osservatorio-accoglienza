import dati from "@/data/province-lite.json";

export type Blocco = {
  affidamenti: number; certi: number; diretti: number; quota_diretti: number;
  quota_diretti_per_importo: number; sotto_soglia: number; affidamenti_40k: number;
  quota_diretti_sotto_soglia: number | null; importo_mediano: number | null;
  prosecuzioni: number; canale_prefettura: number; canale_ente_locale: number;
  enti_gestori: number; copertura_vincitore: number;
};
export type BloccoAnnoLite = {
  affidamenti: number; quota_diretti: number; importo_mediano: number | null; enti_gestori: number;
};
export type Mese = { affidamenti: number; diretti: number; quota_diretti: number; importo_mediano: number | null };
export type Vincitore = { nome: string; cf: string | null; ruolo: string | null };
export type Contratto = { cig: string; data: string; oggetto: string;
  amministrazione: string; ente: string | null; procedura: string; diretto: boolean; modalita: string;
  base: number | null; aggiudicato: number | null; durata_gg: number | null;
  da_accordo: boolean; confidenza: string;
  /** importo ANAC corretto o reso n.d., con la cifra pubblicata (vedi /metodologia#importi) */
  nota_importo?: string;
  /** solo quando i vincitori sono più di uno; il primo è la capogruppo, se ANAC la indica */
  forma?: "raggruppamento" | "consorzio" | "piu_aggiudicatari"; vincitori?: Vincitore[] };

/** Etichetta del ruolo nel contratto; «singolo» e ruolo mancante non hanno etichetta. */
export const etichettaRuolo = (r: string | null) =>
  r === "capogruppo" ? "capogruppo" : r === "mandante" ? "mandante" : r === "consorziata" ? "consorziata"
  : r === "consorzio" ? "consorzio" : r === "ausiliaria" ? "impresa ausiliaria" : null;
export const etichettaForma = (f: Contratto["forma"], n: number) =>
  f === "raggruppamento" ? `raggruppamento di ${n} soggetti` : f === "consorzio" ? `consorzio con ${n} soggetti`
  : `${n} aggiudicatari`;

export type Provincia = {
  provincia: string; totale: Blocco; per_anno: Record<string, BloccoAnnoLite | null>;
  anni_enti: string[];
};

export type ProvinciaDettaglio = {
  per_anno: Record<string, Blocco | null>;
  per_mese: Record<string, Mese | undefined>;
  contratti: Contratto[];
  top_enti: { nome: string; cf: string | null; affidamenti: number }[];
  rapporti_ricorrenti: { amministrazione: string; ente: string; affidamenti_diretti: number }[];
};

export const anni = dati.anni as string[];
export const fonte = dati.fonte;
export const esclusiAMano = (dati as unknown as { esclusi_a_mano: number }).esclusi_a_mano;
export type PiuAggiudicatari = { contratti: number; raggruppamento: number; consorzio: number; piu_aggiudicatari: number; senza_ruolo: number };
export const stazioneEsclusa = (dati as unknown as { stazione_esclusa?: number }).stazione_esclusa ?? null;
export const inesistentiEsclusi = (dati as unknown as { inesistenti_esclusi?: number }).inesistenti_esclusi ?? null;
export const importiCorretti = (dati as unknown as { importi_corretti?: { dal_complessivo: string[]; non_attendibili: string[] } }).importi_corretti ?? null;
export const piuAggiudicatari = (dati as unknown as { piu_aggiudicatari?: PiuAggiudicatari }).piu_aggiudicatari ?? null;
export const aggiornato = (dati as unknown as { aggiornato: string }).aggiornato;
export const totale = dati.totale as unknown as Blocco;
export const perAnno = dati.per_anno as unknown as Record<string, Blocco>;
export type AnnoSerie = { anno: string; affidamenti: number; quota_diretti: number;
  affidamenti_40k: number; quota_diretti_40k: number | null;
  importo_mediano: number; copertura_esito: number };
export const serieAnni = (dati as unknown as { serie_anni: AnnoSerie[] }).serie_anni;
export const perMese = dati.per_mese as unknown as Record<string, Mese | undefined>;
export const amministrazioni = dati.amministrazioni;
export const province = dati.province as unknown as Provincia[];

export function slug(nome: string) {
  return nome.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}
const MINUSCOLE = new Set(["e", "della", "nell"]);
export function nomeProvincia(nome: string) {
  return nome.toLowerCase().replace(/[\p{L}]+/gu, (parola, i: number) =>
    MINUSCOLE.has(parola) && i > 0 ? parola : parola[0].toUpperCase() + parola.slice(1));
}
export const nProvincia = (nome: string) =>
  nome === "SUD SARDEGNA" ? "nella provincia del Sud Sardegna" : `in provincia di ${nomeProvincia(nome)}`;

export function descrizioneProvincia(p: Provincia) {
  const t = p.totale;
  const contratti = `${nItal(t.affidamenti)} ${t.affidamenti === 1 ? "contratto" : "contratti"}`;
  const base = `${contratti} dal ${anni[0]} al ${anni[anni.length - 1]}, ${nItal(t.diretti)} con affidamento diretto. ` +
    `Importi ed enti gestori ${nProvincia(p.provincia)}, da dati ANAC.`;
  return base;
}

export const trovaProvincia = (s: string) => province.find((p) => slug(p.provincia) === s);
// Controllo di build (da generateStaticParams delle pagine provincia): per ogni anno, province + contratti senza provincia
// = totale nazionale, sia per tutti i contratti sia per quelli da 40.000 € in su. Se non tornano la build fallisce.
export const senzaProvincia = (dati as unknown as { senza_provincia: Record<string, { affidamenti: number; affidamenti_40k: number }> }).senza_provincia;
export async function verificaSommeProvince() {
  const det = await Promise.all(province.map((p) => caricaDettaglioProvincia(slug(p.provincia))));
  const errori: string[] = [];
  for (const s of serieAnni) {
    for (const campo of ["affidamenti", "affidamenti_40k"] as const) {
      const somma = det.reduce((n, d) => n + (d.per_anno[s.anno]?.[campo] ?? 0), 0);
      if (somma + senzaProvincia[s.anno][campo] !== s[campo]) errori.push(`${s.anno} ${campo}: ${somma} + ${senzaProvincia[s.anno][campo]} invece di ${s[campo]}`);
    }
  }
  if (errori.length) throw new Error(`Le province non sommano al totale: ${errori.join("; ")}`);
}
export async function caricaDettaglioProvincia(slug: string): Promise<ProvinciaDettaglio> {
  const mod = await import(`@/data/provincia/${slug}.json`);
  const d = mod.default as unknown as ProvinciaDettaglio;
  // l'etichetta «affidamento diretto» dell'elenco conta le stesse cose del numeratore della quota
  const p = trovaProvincia(slug);
  const etichettati = d.contratti.filter((c) => c.modalita === "diretto").length;
  if (p && etichettati !== p.totale.diretti)
    throw new Error(`${slug}: ${etichettati} contratti con etichetta «affidamento diretto» nell'elenco, ${p.totale.diretti} nel numeratore della quota`);
  return d;
}
export const euro = (n: number | null) =>
  n === null ? "n.d." : new Intl.NumberFormat("it-IT",
    { style: "currency", currency: "EUR", maximumFractionDigits: 0, useGrouping: "always" }).format(n);
export const euroCent = (n: number) =>
  new Intl.NumberFormat("it-IT", { style: "currency", currency: "EUR", minimumFractionDigits: 2, useGrouping: "always" }).format(n);
export const nItal2 = (n: number) =>
  n.toLocaleString("it-IT", { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: "always" });
const MESI_LUNGHI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
  "settembre", "ottobre", "novembre", "dicembre"];
export const dataLunga = (iso: string) => {
  const [a, m, g] = iso.split("-");
  return `${+g} ${MESI_LUNGHI[+m - 1]} ${a}`;
};
export const nItal = (n: number) => n.toLocaleString("it-IT", { useGrouping: "always" });
/** Percentuale all'italiana, una cifra decimale: 54,3% */
export const pct = (n: number) => `${n.toLocaleString("it-IT", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;


import msnaRaw from "@/data/msna.json";
export type MsnaPunto = { periodo: string; presenti: number; tipo?: string };
export type MsnaRegione = { regione: string; ultimo: number; primo: number; serie: MsnaPunto[] };
export type MsnaData = {
  primo_periodo: string; ultimo_periodo: string; totale_ultimo: number;
  nazionale: MsnaPunto[]; regioni: MsnaRegione[];
  ultimo_totale_periodo: string; ultimo_totale: number;
};
import msnaAttesi from "@/data/msna-attesi.json";
export const msnaData = msnaRaw as unknown as MsnaData;

// Controlli sui dati dei minori: valori letti a mano dai report del Ministero e somma delle regioni uguale al totale nazionale
// di ogni mese. Se non tornano la build fallisce (gli stessi controlli sono in script/estrai_msna.py).
(function verificaMsna(d: MsnaData) {
  const errori: string[] = [];
  const mensili = new Map(d.nazionale.filter((p) => p.tipo === "mensile").map((p) => [p.periodo, p.presenti]));
  for (const a of msnaAttesi) {
    if (mensili.get(a.periodo) !== a.presenti) errori.push(`${a.periodo}: ${mensili.get(a.periodo)} invece di ${a.presenti}`);
  }
  for (const [periodo, totale] of mensili) {
    const somma = d.regioni.reduce((n, r) => n + (r.serie.find((p) => p.periodo === periodo)?.presenti ?? 0), 0);
    if (somma !== totale) errori.push(`${periodo}: regioni ${somma}, totale ${totale}`);
  }
  if (errori.length) throw new Error(`Dati MSNA non coerenti: ${errori.join("; ")}`);
})(msnaData);
