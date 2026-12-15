// PROTOTYPE (after): the saved page's lines around the quote as markdown (headings, bold, lists, tables, links),
// the quote still highlighted. Raw HTML and images are never drawn.
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";

const OPEN = "\uE000";
const CLOSE = "\uE001";

interface Node {
  type: string;
  value?: string;
  children?: Node[];
  data?: Record<string, unknown>;
}

/** Wraps the text between OPEN and CLOSE in <mark>, also when the quote spans several text nodes. */
function remarkMarkQuote() {
  return (tree: Node) => {
    let open = false;
    const walk = (node: Node) => {
      if (!node.children) return;
      const out: Node[] = [];
      for (const child of node.children) {
        if (child.type !== "text" || child.value === undefined) {
          walk(child);
          out.push(child);
          continue;
        }
        let buf = "";
        const flush = () => {
          if (!buf) return;
          const text: Node = { type: "text", value: buf };
          out.push(open ? { type: "mark", data: { hName: "mark" }, children: [text] } : text);
          buf = "";
        };
        for (const ch of child.value) {
          if (ch === OPEN || ch === CLOSE) {
            flush();
            open = ch === OPEN;
          } else buf += ch;
        }
        flush();
      }
      node.children = out;
    };
    walk(tree);
  };
}

/** A page line break stays a line break (markdown would join the lines), except in tables. */
const hardBreaks = (md: string) =>
  md
    .split("\n")
    .map((l) => (l.trim() === "" || l.trimStart().startsWith("|") ? l : `${l}  `))
    .join("\n");

export function QuoteMarkdown({ before, quote, after }: { before: string; quote: string; after: string }) {
  return (
    <div className="grid gap-2 rounded-md bg-muted px-3 py-2.5 text-[0.8125rem] leading-relaxed [overflow-wrap:anywhere] [&_h1]:font-semibold [&_h2]:font-semibold [&_h3]:font-semibold [&_li]:ml-4 [&_ol]:list-decimal [&_strong]:font-semibold [&_table]:text-xs [&_td]:border [&_td]:border-border [&_td]:px-1.5 [&_th]:border [&_th]:border-border [&_th]:px-1.5 [&_ul]:list-disc">
      <Markdown
        remarkPlugins={[remarkGfm, remarkMarkQuote]}
        skipHtml
        disallowedElements={["img"]}
        components={{
          a: ({ children, href }) => (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {children}
            </a>
          ),
        }}
      >
        {hardBreaks(`${before}${OPEN}${quote}${CLOSE}${after}`)}
      </Markdown>
    </div>
  );
}
