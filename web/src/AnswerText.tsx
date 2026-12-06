// A follow-up answer as safe markdown: bold, lists, links and tables (GFM), never raw HTML or images. Each
// citation number in it, written inline as [n] or listed with the answer, opens its source like the matrix's.
// While a new answer is typed out (#42), only its first `words` are drawn: the rendered answer is cut, not the
// markdown, so bold text, tables and cite buttons appear as they are while it grows.
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { CiteButton } from "@/components/LabelTag";

/** The bits of an mdast node this file touches. */
interface MdNode {
  type: string;
  value?: string;
  children?: MdNode[];
  data?: Record<string, unknown>;
}

const CITE = /\[(\d+)\]/g;

/** Turns each "[n]" in plain text into a `cite` element carrying n, so `components.cite` can draw it as a
 * cite button. Only a number with a claim to open becomes one; any other "[n]" stays text. Code spans are left
 * alone (they are not text nodes), and so are link text (a button inside a link is invalid) and a table's
 * header row. */
function remarkCites({ canOpen }: { canOpen: (n: number) => boolean }) {
  const split = (value: string): MdNode[] => {
    const out: MdNode[] = [];
    let last = 0;
    for (const m of value.matchAll(CITE)) {
      if (!canOpen(Number(m[1]))) continue;
      const at = m.index ?? 0;
      if (at > last) out.push({ type: "text", value: value.slice(last, at) });
      out.push({ type: "cite", children: [], data: { hName: "cite", hProperties: { dataN: m[1] } } });
      last = at + m[0].length;
    }
    if (last < value.length) out.push({ type: "text", value: value.slice(last) });
    return out;
  };
  const skip = new Set(["link", "linkReference"]);
  const walk = (node: MdNode) => {
    if (!node.children) return;
    node.children = node.children.flatMap((child, i) => {
      if (child.type === "text" && child.value) return split(child.value);
      const headerRow = node.type === "table" && i === 0;
      if (!skip.has(child.type) && !headerRow) walk(child);
      return [child];
    });
  };
  return (tree: MdNode) => walk(tree);
}

const SPACE = /(\s+)/;
const wordsIn = (value: string) => value.split(SPACE).filter((t) => t.trim()).length;
/** The first `n` words of `value`, with the spaces between them. */
const firstWords = (value: string, n: number) => {
  const out: string[] = [];
  let left = n;
  for (const token of value.split(SPACE)) {
    if (!token.trim()) {
      out.push(token);
      continue;
    }
    if (left === 0) break;
    out.push(token);
    left -= 1;
  }
  return out.join("").trimEnd();
};
/** A node whose `value` is words: text and code. */
const isText = (node: MdNode) =>
  ["text", "inlineCode", "code"].includes(node.type) && node.value !== undefined;

/** Counts the answer's words (a cite button is one) for `count`, then, when `words` is set, keeps only the
 * first that many, in reading order: every node after the cut is dropped, the one at the cut is shortened. */
function remarkUpTo({ words, count }: { words?: number; count?: (total: number) => void }) {
  const total = (node: MdNode): number =>
    node.type === "cite"
      ? 1
      : isText(node)
        ? wordsIn(node.value ?? "")
        : (node.children ?? []).reduce((n, c) => n + total(c), 0);
  return (tree: MdNode) => {
    count?.(total(tree));
    if (words === undefined) return;
    let left = words;
    const cut = (node: MdNode) => {
      const kept: MdNode[] = [];
      for (const child of node.children ?? []) {
        if (left <= 0) break;
        if (child.type === "cite") left -= 1;
        else if (isText(child)) {
          const n = wordsIn(child.value ?? "");
          if (n > left) child.value = firstWords(child.value ?? "", left);
          left -= Math.min(n, left);
        } else cut(child);
        kept.push(child);
      }
      if (node.children) node.children = kept;
    };
    cut(tree);
  };
}

export function AnswerText({
  text,
  citations,
  openCitation,
  canOpen,
  onOpen,
  words,
  onWords,
}: {
  text: string;
  /** The citations the answer lists; any not written inline are added at its end. */
  citations: number[];
  /** The citation whose panel is open, if any. */
  openCitation: number | null;
  /** Whether a citation number has a claim to open. */
  canOpen: (n: number) => boolean;
  onOpen: (n: number, opener: HTMLButtonElement) => void;
  /** Draw only the answer's first this many words (a cite button is one); all of it when not set. */
  words?: number;
  /** Told how many words the whole answer has, each time it is drawn. */
  onWords?: (total: number) => void;
}) {
  const inline = new Set([...text.matchAll(CITE)].map((m) => Number(m[1])));
  const rest = citations.filter((c) => !inline.has(c));
  const source = rest.length ? `${text} ${rest.map((c) => `[${c}]`).join("")}` : text;

  const components: Components = {
    // Only numbers with a claim become `cite` (see remarkCites).
    cite: (props) => {
      const n = Number((props as Record<string, unknown>)["data-n"]);
      return <CiteButton n={n} open={openCitation === n} onOpen={(button) => onOpen(n, button)} />;
    },
    a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noreferrer noopener" />,
    // A real table, so it copies into a spreadsheet as rows and columns; it scrolls sideways on a phone.
    table: ({ node: _node, ...props }) => (
      <div className="my-2 overflow-x-auto">
        <table {...props} className="w-full border-collapse text-left text-sm" />
      </div>
    ),
    th: ({ node: _node, ...props }) => (
      <th
        {...props}
        className="border-b border-border py-1.5 pr-4 text-xs font-medium text-muted-foreground"
      />
    ),
    td: ({ node: _node, ...props }) => (
      <td {...props} className="border-b border-border py-1.5 pr-4 align-top" />
    ),
  };

  return (
    <div className="grid max-w-[70ch] gap-2 text-foreground [&_ol]:list-decimal [&_ol]:pl-5 [&_strong]:font-semibold [&_strong]:text-ink-strong [&_ul]:list-disc [&_ul]:pl-5">
      <Markdown
        remarkPlugins={[remarkGfm, [remarkCites, { canOpen }], [remarkUpTo, { words, count: onWords }]]}
        components={components}
        disallowedElements={["img"]}
      >
        {source}
      </Markdown>
    </div>
  );
}
