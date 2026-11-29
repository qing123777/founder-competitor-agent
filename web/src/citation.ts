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

/** A text directive's parts: `#:~:text=[prefix-,]start[,end][,-suffix]`. */
interface Directive {
  prefix?: string;
  start: string;
  end?: string;
  suffix?: string;
}

/** Percent-encode a text fragment term. `-`, `,` and `&` have a meaning in fragment syntax; the URI encoder
 * already escapes `,` and `&`, but not `-`. */
const encodeTerm = (term: string) => encodeURIComponent(term).replace(/-/g, "%2D");

const directiveText = (d: Directive) =>
  (d.prefix ? `${encodeTerm(d.prefix)}-,` : "") +
  encodeTerm(d.start) +
  (d.end ? `,${encodeTerm(d.end)}` : "") +
  (d.suffix ? `,-${encodeTerm(d.suffix)}` : "");

/** One block of the saved page (a heading, paragraph, list item or table cell) and where its text starts in
 * the saved page. A text fragment term never matches across two blocks. */
interface Block {
  text: string;
  at: number;
}

/** Markdown that the live page does not show as text: heading, list and quote markers, table rules. */
const MARKER = /^(?:#{1,6}\s+|[-*+]\s+|\d+[.)]\s+|>\s*)+/;
const TABLE_RULE = /^:?-{3,}:?$/;

/** The saved page (Markdown, `pages.html_to_markdown`) as blocks: one per line, one per cell of a table row
 * (a line starting with `|`). This approximates the live page's blocks: hidden text, or text the live page
 * draws with JavaScript, is not told apart. */
function blocksOf(saved: string): Block[] {
  const out: Block[] = [];
  let lineAt = 0;
  for (const line of saved.split("\n")) {
    let cellAt = lineAt;
    for (const cell of line.trimStart().startsWith("|") ? line.split("|") : [line]) {
      let at = cellAt + cell.length - cell.trimStart().length;
      let text = cell.trim();
      const marker = MARKER.exec(text);
      if (marker) {
        text = text.slice(marker[0].length);
        at += marker[0].length;
      }
      if (text && !TABLE_RULE.test(text)) out.push({ text, at });
      cellAt += cell.length + 1;
    }
    lineAt += line.length + 1;
  }
  return out;
}

const oneSpace = (s: string) => s.replace(/\s+/g, " ");
const collapse = (s: string) => oneSpace(s).trim();
/** How the browser compares text: any case, a run of whitespace as one space. */
const fold = (s: string) => oneSpace(s).toLowerCase();
const isWordChar = (c: string | undefined) => c !== undefined && /[\p{L}\p{N}]/u.test(c);
/** A word boundary sits at `i` unless letters or digits are on both sides of it. */
const boundaryAt = (s: string, i: number) => !isWordChar(s[i - 1]) || !isWordChar(s[i]);

interface Point {
  block: number;
  at: number;
}
interface Match {
  from: Point;
  to: Point;
}

const samePoint = (a: Point, b: Point) => a.block === b.block && a.at === b.at;
const sameMatch = (a: Match, b: Match) => samePoint(a.from, b.from) && samePoint(a.to, b.to);

/** Where the browser would highlight a directive on these (folded) blocks: its first match, found the way
 * the text fragment spec does (terms start on a word boundary, and end on one unless an end term follows;
 * prefix and suffix sit next to them past whitespace, or in the block before or after; no term across two
 * blocks). Null when nothing matches. */
function firstMatch(folded: string[], d: Directive): Match | null {
  const start = fold(d.start);
  const end = d.end ? fold(d.end) : null;
  const prefix = d.prefix ? fold(d.prefix) : null;
  const suffix = d.suffix ? fold(d.suffix) : null;
  const endsBefore = (b: number, at: number, term: string) => {
    let text = folded[b].slice(0, at).trimEnd();
    if (!text && b > 0) text = folded[b - 1];
    return text.endsWith(term) && boundaryAt(text, text.length - term.length);
  };
  const startsAfter = (b: number, at: number, term: string) => {
    let text = folded[b].slice(at).trimStart();
    if (!text && b + 1 < folded.length) text = folded[b + 1];
    return text.startsWith(term) && boundaryAt(text, term.length);
  };
  const hits = (b: number, term: string, from: number, endBounded: boolean) => {
    const text = folded[b];
    const found: number[] = [];
    for (let i = text.indexOf(term, from); i >= 0; i = text.indexOf(term, i + 1)) {
      if (boundaryAt(text, i) && (!endBounded || boundaryAt(text, i + term.length))) found.push(i);
    }
    return found;
  };

  for (let b = 0; b < folded.length; b++) {
    for (const i of hits(b, start, 0, end === null)) {
      if (prefix && !endsBefore(b, i, prefix)) continue;
      const startEnd = i + start.length;
      if (end === null) {
        if (suffix && !startsAfter(b, startEnd, suffix)) continue;
        return { from: { block: b, at: i }, to: { block: b, at: startEnd } };
      }
      for (let eb = b; eb < folded.length; eb++) {
        for (const j of hits(eb, end, eb === b ? startEnd : 0, true)) {
          if (suffix && !startsAfter(eb, j + end.length, suffix)) continue;
          return { from: { block: b, at: i }, to: { block: eb, at: j + end.length } };
        }
      }
    }
  }
  return null;
}

/** Longest quote used whole as the start term; a longer one becomes a start and an end term. */
const MAX_WHOLE = 300;
const MAX_RANGE_WORDS = 5;
const MAX_CONTEXT_WORDS = 3;

/** A directive built from the saved page, so its terms are the page's own text: the shortest one whose first
 * match on the saved page is the quote. Null when the quote is not on the saved page. */
function fromSavedPage(saved: string, quote: string): Directive | null {
  const range = findQuote(saved, quote);
  if (!range) return null;
  const blocks = blocksOf(saved);
  const first = blocks.findIndex((b) => b.at + b.text.length > range[0]);
  let last = -1;
  blocks.forEach((b, i) => {
    if (b.at < range[1]) last = i;
  });
  if (first < 0 || last < first) return null;
  const head = blocks[first].text;
  const tail = blocks[last].text;
  // The quote's ends inside their blocks, widened to whole words: a term must start and end on a boundary.
  let s = Math.max(0, range[0] - blocks[first].at);
  let e = Math.min(tail.length, range[1] - blocks[last].at);
  while (s > 0 && !boundaryAt(head, s)) s--;
  while (e < tail.length && !boundaryAt(tail, e)) e++;
  const target: Match = {
    from: { block: first, at: fold(head.slice(0, s)).length },
    to: { block: last, at: fold(tail.slice(0, e)).length },
  };

  // The words around the quote, for a prefix or suffix: from its own block, or else the block next to it.
  const words = (text: string) => (text ? text.split(" ") : []);
  const blockText = (i: number) => collapse(blocks[i]?.text ?? "");
  const wordsBefore = words(collapse(head.slice(0, s)) || blockText(first - 1));
  const wordsAfter = words(collapse(tail.slice(e)) || blockText(last + 1));
  const startWords = words(collapse(first === last ? head.slice(s, e) : head.slice(s)));
  const endWords = words(collapse(first === last ? head.slice(s, e) : tail.slice(0, e)));

  const bare: Directive[] = [];
  if (first === last && e - s <= MAX_WHOLE) bare.push({ start: startWords.join(" ") });
  for (let n = 1; n <= MAX_RANGE_WORDS; n++) {
    if (first === last && 2 * n > startWords.length) break;
    bare.push({ start: startWords.slice(0, n).join(" "), end: endWords.slice(-n).join(" ") });
  }
  const folded = blocks.map((b) => fold(b.text));
  const prefixOf = (k: number) => (k <= wordsBefore.length ? wordsBefore.slice(-k).join(" ") : undefined);
  const suffixOf = (k: number) => (k <= wordsAfter.length ? wordsAfter.slice(0, k).join(" ") : undefined);
  for (const d of bare) {
    const tries: Directive[] = [d];
    for (let k = 1; k <= MAX_CONTEXT_WORDS; k++) {
      const prefix = prefixOf(k);
      const suffix = suffixOf(k);
      if (prefix) tries.push({ ...d, prefix });
      if (suffix) tries.push({ ...d, suffix });
      if (prefix && suffix) tries.push({ ...d, prefix, suffix });
    }
    for (const t of tries) {
      const match = firstMatch(folded, t);
      if (match && sameMatch(match, target)) return t;
    }
  }
  // Last resort: the quote's first words alone (in a price quote, the price, with the plan name before it
  // as prefix), so the link still lands at the quote's start without covering all of it.
  for (let n = 1; n <= Math.min(startWords.length, MAX_RANGE_WORDS); n++) {
    const start = startWords.slice(0, n).join(" ");
    for (const prefix of [undefined, prefixOf(1), prefixOf(2), prefixOf(3)]) {
      const match = firstMatch(folded, { prefix, start });
      if (match && samePoint(match.from, target.from)) return { prefix, start };
    }
  }
  return null;
}

/** A directive from the quote alone, when there is no saved page to build it from: a quote across table
 * cells or lines uses its first and last part as start and end. */
function fromQuote(quote: string): Directive | null {
  const parts = quote
    .split(/\s*\|\s*|\n/)
    .map(collapse)
    .filter(Boolean);
  if (parts.length === 0) return null;
  return parts.length === 1 ? { start: parts[0] } : { start: parts[0], end: parts[parts.length - 1] };
}

/** The live page's link, scrolled to the quote with a text fragment (`#:~:text=`). With the saved page, the
 * fragment uses the page's own words and enough of them to point at the quote and nowhere earlier; the
 * browser drops a fragment that does not match, so the link then opens at the top. */
export function liveQuoteUrl(url: string, quote: string, savedPage?: string): string {
  const hash = url.indexOf("#");
  const base = hash < 0 ? url : url.slice(0, hash);
  const keptAnchor = hash < 0 ? "" : url.slice(hash + 1).split(":~:")[0];
  const directive = (savedPage ? fromSavedPage(savedPage, quote) : null) ?? fromQuote(quote);
  if (!directive) return url;
  return `${base}#${keptAnchor}:~:text=${directiveText(directive)}`;
}
