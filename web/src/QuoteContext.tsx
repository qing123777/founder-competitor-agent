// The saved page's lines around a quote, drawn as safe markdown (headings, bold, lists, tables, links) with the
// quote highlighted in <mark>. Like AnswerText: never raw HTML, never images. A line break on the page stays a
// line break.
import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

/** Private-use characters that mark where the quote starts and ends in the markdown source. */
const OPEN = "";
const CLOSE = "";

/** The bits of an mdast node this file touches. */
interface MdNode {
  type: string;
  value?: string;
  children?: MdNode[];
  data?: Record<string, unknown>;
}

/** Wraps the text between OPEN and CLOSE in <mark>, also when the quote spans several text nodes (bold text,
 * a link, table cells). */
function remarkMarkQuote() {
  return (tree: MdNode) => {
    let inside = false;
    const walk = (node: MdNode) => {
      if (!node.children) return;
      const out: MdNode[] = [];
      for (const child of node.children) {
        if (child.type !== "text" || child.value === undefined) {
          walk(child);
          out.push(child);
          continue;
        }
        let text = "";
        const flush = () => {
          if (!text) return;
          const piece: MdNode = { type: "text", value: text };
          out.push(inside ? { type: "mark", data: { hName: "mark" }, children: [piece] } : piece);
          text = "";
        };
        for (const ch of child.value) {
          if (ch === OPEN || ch === CLOSE) {
            flush();
            inside = ch === OPEN;
          } else text += ch;
        }
        flush();
      }
      node.children = out;
    };
    walk(tree);
  };
}

/** Markdown joins lines that are not separated by a blank line; a trailing double space keeps each break.
 * Table rows are left as they are, or the table would not parse. */
export const keepLineBreaks = (md: string) =>
  md
    .split("\n")
    .map((line) => (line.trim() === "" || line.trimStart().startsWith("|") ? line : `${line}  `))
    .join("\n");

const components: Components = {
  a: ({ node: _node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer" />,
};

export function QuoteContext({ before, quote, after }: { before: string; quote: string; after: string }) {
  return (
    <div className="grid gap-2 rounded-md bg-muted px-3 py-2.5 text-[0.8125rem] leading-relaxed [overflow-wrap:anywhere] [&_h1]:font-semibold [&_h2]:font-semibold [&_h3]:font-semibold [&_h4]:font-semibold [&_li]:ml-4 [&_ol]:list-decimal [&_strong]:font-semibold [&_table]:text-xs [&_td]:border [&_td]:border-border [&_td]:px-1.5 [&_th]:border [&_th]:border-border [&_th]:px-1.5 [&_ul]:list-disc">
      <Markdown
        remarkPlugins={[remarkGfm, remarkMarkQuote]}
        skipHtml
        disallowedElements={["img"]}
        components={components}
      >
        {keepLineBreaks(`${before}${OPEN}${quote}${CLOSE}${after}`)}
      </Markdown>
    </div>
  );
}
