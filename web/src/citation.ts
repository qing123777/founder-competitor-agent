/** Helpers for the citation side panel: where a quote sits in the saved page, and a live link to it. */

const TYPOGRAPHY: Record<string, string> = {
  "‘": "'",
  "’": "'",
  "‚": "'",
  "‛": "'",
  "′": "'",
  "“": '"',
  "”": '"',
  "„": '"',
  "″": '"',
  "‐": "-",
  "‑": "-",
  "‒": "-",
  "–": "-",
  "—": "-",
  "−": "-",
  "|": " ",
};

/** Normalised text plus, for each normalised character, the index of the original character it came from.
 * Same rules as the server's quote check (`pages.quote_on_page`), so a quote it found is found here too. */
function normalise(text: string): { norm: string; from: number[] } {
  let norm = "";
  const from: number[] = [];
  for (let i = 0; i < text.length; i++) {
    let chars = text[i].normalize("NFKC");
    chars = [...chars].map((c) => TYPOGRAPHY[c] ?? c).join("");
    for (const c of chars) {
      if (/\s/.test(c)) {
        if (norm === "" || norm.endsWith(" ")) continue;
        norm += " ";
        from.push(i);
      } else {
        const lower = c.toLowerCase();
        norm += lower;
        for (let k = 0; k < lower.length; k++) from.push(i);
      }
    }
  }
  return { norm, from };
}

/** The [start, end) range of the quote in the page text, or null when it is not there. First hit only. */
export function findQuote(text: string, quote: string): [number, number] | null {
  const q = normalise(quote).norm.trim();
  if (!q) return null;
  const page = normalise(text);
  const at = page.norm.indexOf(q);
  if (at < 0) return null;
  return [page.from[at], page.from[at + q.length - 1] + 1];
}

/** Percent-encode a text fragment term. `-` and `,` have a meaning in fragment syntax. */
const encodeTerm = (term: string) => encodeURIComponent(term).replace(/-/g, "%2D");

/** The live page's link, scrolled to the quote with a text fragment (`#:~:text=`). A fragment term must
 * start and end inside one block, so a quote across table cells uses its first and last cell as a range. */
export function liveQuoteUrl(url: string, quote: string): string {
  const hash = url.indexOf("#");
  const base = hash < 0 ? url : url.slice(0, hash);
  const keptAnchor = hash < 0 ? "" : url.slice(hash + 1).split(":~:")[0];
  const parts = quote
    .split(/\s*\|\s*|\n/)
    .map((p) => p.trim().replace(/\s+/g, " "))
    .filter(Boolean);
  if (parts.length === 0) return url;
  const terms = parts.length === 1 ? [parts[0]] : [parts[0], parts[parts.length - 1]];
  return `${base}#${keptAnchor}:~:text=${terms.map(encodeTerm).join(",")}`;
}
