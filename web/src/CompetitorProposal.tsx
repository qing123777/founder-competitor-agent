// The competitor confirmation step: plain and functional on purpose. The UI redesign restyles it (an overlap
// map plus a detail table); keep the roles and labels, which the tests and the end-to-end test use.
import { type FormEvent, useState } from "react";
import type { CompetitorChoice, Proposal, ProposedCompetitor, Tag, TagKind } from "./api";

export const MAX_COMPETITORS = 5;

const KIND_NAMES: Record<TagKind, string> = {
  does: "what it does",
  customer: "customer type",
  pricing_unit: "pricing unit",
};
const KINDS: TagKind[] = ["does", "customer", "pricing_unit"];

const ORIGIN_TEXT: Record<string, string> = {
  "knowledge base": "From the company directory",
  "web search": "Found by web search, not in the company directory",
};

interface Item extends CompetitorChoice {
  key: number;
  proposed?: ProposedCompetitor;
}

const describeTags = (tags: Tag[]) => tags.map((t) => `${KIND_NAMES[t.kind]}: ${t.value}`).join("; ");

export interface CompetitorProposalProps {
  proposal: Proposal;
  onConfirm: (competitors: CompetitorChoice[]) => Promise<void> | void;
}

export function CompetitorProposal({ proposal, onConfirm }: CompetitorProposalProps) {
  const [items, setItems] = useState<Item[]>(() =>
    proposal.competitors.map((c, key) => ({ key, name: c.name, pricing_url: c.pricing_url, proposed: c })),
  );
  const [nextKey, setNextKey] = useState(proposal.competitors.length);
  const [replacing, setReplacing] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const replaced = items.find((i) => i.key === replacing);
  const full = items.length >= MAX_COMPETITORS && !replaced;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return setProblem("Give the competitor's name.");
    if (!/^https?:\/\/\S+$/.test(url.trim()))
      return setProblem("Give its pricing page as a web address starting with https://.");
    const item: Item = { key: nextKey, name: name.trim(), pricing_url: url.trim() };
    setNextKey(nextKey + 1);
    setItems(replaced ? items.map((i) => (i.key === replaced.key ? item : i)) : [...items, item]);
    setReplacing(null);
    setName("");
    setUrl("");
    setProblem(null);
  };

  const confirm = async () => {
    setSending(true);
    try {
      await onConfirm(items.map(({ name, pricing_url }) => ({ name, pricing_url })));
    } finally {
      setSending(false);
    }
  };

  return (
    <section aria-label="Competitor proposal" className="proposal">
      <h2>Competitors to compare</h2>
      {proposal.product_tags.length ? (
        <p>Your product, as the agent read it: {describeTags(proposal.product_tags)}.</p>
      ) : null}
      {proposal.note ? <p>{proposal.note}</p> : null}
      <p>
        No price search starts until you confirm this list. Remove, add or replace competitors first if you
        like.
      </p>

      <ul aria-label="Competitors">
        {items.map((item) => (
          <li key={item.key} aria-label={item.name}>
            <strong>{item.name}</strong>{" "}
            <span>{item.proposed ? ORIGIN_TEXT[item.proposed.origin] : "Added by you"}</span>
            {item.proposed?.what_it_does ? <div>{item.proposed.what_it_does}</div> : null}
            {item.proposed ? (
              <div>
                Why: shares {describeTags(item.proposed.overlap)}
                {item.proposed.origin === "web search"
                  ? " (tags read by the agent from search results, not checked)"
                  : ""}
              </div>
            ) : null}
            <div>
              <a href={item.pricing_url} target="_blank" rel="noreferrer">
                {item.pricing_url}
              </a>
            </div>
            <button type="button" onClick={() => setItems(items.filter((i) => i.key !== item.key))}>
              Remove {item.name}
            </button>{" "}
            <button type="button" onClick={() => setReplacing(item.key)}>
              Replace {item.name}
            </button>
          </li>
        ))}
      </ul>

      {items.some((i) => i.proposed) ? (
        <table aria-label="Tag overlap">
          <thead>
            <tr>
              <th>Competitor</th>
              {KINDS.map((k) => (
                <th key={k}>Shares {KIND_NAMES[k]}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {items
              .filter((i) => i.proposed)
              .map((i) => (
                <tr key={i.key}>
                  <td>{i.name}</td>
                  {KINDS.map((k) => (
                    <td key={k}>
                      {i.proposed?.overlap
                        .filter((t) => t.kind === k)
                        .map((t) => t.value)
                        .join(", ") || "–"}
                    </td>
                  ))}
                </tr>
              ))}
          </tbody>
        </table>
      ) : null}

      <form onSubmit={submit} aria-label={replaced ? `Replace ${replaced.name}` : "Add a competitor"}>
        <label htmlFor="competitor-name">Competitor name</label>
        <input id="competitor-name" value={name} onChange={(e) => setName(e.target.value)} />
        <label htmlFor="competitor-pricing">Pricing page</label>
        <input
          id="competitor-pricing"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://example.com/pricing"
        />
        {replaced ? (
          <>
            <button type="submit">
              Put {name.trim() || "it"} in place of {replaced.name}
            </button>{" "}
            <button type="button" onClick={() => setReplacing(null)}>
              Cancel
            </button>
          </>
        ) : (
          <button type="submit" disabled={full}>
            Add competitor
          </button>
        )}
        {full ? <span> At most {MAX_COMPETITORS} competitors per run.</span> : null}
        {problem ? <p role="alert">{problem}</p> : null}
      </form>

      <button
        type="button"
        disabled={!items.length || items.length > MAX_COMPETITORS || sending}
        onClick={confirm}
      >
        Confirm competitors
      </button>
    </section>
  );
}
