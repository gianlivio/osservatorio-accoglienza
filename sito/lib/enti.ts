import indice from "@/data/enti.json";

export type EnteIndice = { nome: string; slug: string; cf: string; affidamenti: number };
export type ContrattoEnte = {
  cig: string; data: string; oggetto: string; amministrazione: string; procedura: string;
  diretto: boolean; modalita: string; base: number | null; aggiudicato: number | null;
  nota_importo?: string;
  provincia: string | null;
  /** ruolo dell'ente nel contratto e numero degli altri aggiudicatari (dati rigenerati da dicembre 2026) */
  ruolo?: string | null; altri?: number;
  forma?: "raggruppamento" | "consorzio" | "piu_aggiudicatari";
  vincitori?: { nome: string; cf: string | null; ruolo: string | null }[];
};
export type EnteDettaglio = {
  nome: string; cf: string; affidamenti: number; diretti: number; quota_diretti: number;
  per_anno: Record<string, { affidamenti: number; diretti: number; quota_diretti: number }>;
  province: { provincia: string; affidamenti: number }[];
  contratti: ContrattoEnte[];
  condivisi?: number;
};

export const enti = indice as EnteIndice[];
export const trovaEnte = (s: string) => enti.find((e) => e.slug === s);
export const slugEnteDaCf = new Map(enti.map((e) => [e.cf, e.slug]));
export async function caricaEnte(slug: string): Promise<EnteDettaglio> {
  const mod = await import(`@/data/ente/${slug}.json`);
  const d = mod.default as unknown as EnteDettaglio;
  const etichettati = d.contratti.filter((c) => c.modalita === "diretto").length;
  if (etichettati !== d.diretti)
    throw new Error(`${slug}: ${etichettati} contratti con etichetta «affidamento diretto» nell'elenco, ${d.diretti} nel numeratore della quota`);
  return d;
}
