// PROTOTYPE (throwaway, branch prototype-11-13).
// Three variants of the #11 competitor proposal and confirmation step, switchable via ?variant=, on
// #/prototype/proposal. Stub data only; nothing is sent to the API.
import { type FormEvent, useState } from "react";
import {
  MAX_COMPETITORS,
  overlap,
  overlapsOn,
  PRODUCT_DESCRIPTION,
  PRODUCT_TAGS,
  type Proposal,
  TAG_KIND_NAMES,
  type TagKind,
  useCompetitorList,
} from "./proposalStub";

const KINDS: TagKind[] = ["does", "customer", "pricing_unit"];

type ListApi = ReturnType<typeof useCompetitorList>;

function WebBadge() {
  return <span className="p-badge-web">Found by web search, not in the directory</span>;
}

function Confirmed({ api }: { api: ListApi }) {
  return (
    <section className="p-card p-confirmed" aria-label="Competitors confirmed">
      <h2>Searching prices for {api.list.length} competitors</h2>
      <p>{api.list.map((p) => p.name).join(", ")}</p>
      <p className="muted">The main agent is reading their pricing pages now.</p>
      <a href="#/prototype/progress?variant=A">Watch the run</a>
    </section>
  );
}

/** Free-text add for a company the agent did not propose. */
function AddByName({ api, onDone }: { api: ListApi; onDone?: () => void }) {
  const [name, setName] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const n = name.trim();
    if (!n || api.full) return;
    const p: Proposal = {
      id: `user-${n.toLowerCase()}`,
      name: n,
      website: "",
      origin: "web",
      whatItDoes: "Added by you. The agent reads its pages during the run.",
      tags: [],
    };
    api.addCustom(p);
    setName("");
    onDone?.();
  };
  return (
    <form className="p-addname" onSubmit={submit}>
      <input
        aria-label="Add a competitor by name or website"
        placeholder="Add by name or website"
        value={name}
        onChange={(e) => setName(e.target.value)}
        disabled={api.full}
      />
      <button type="submit" className="p-btn-secondary" disabled={api.full || !name.trim()}>
        Add
      </button>
    </form>
  );
}

/* ---------------------------------------------------------------- Variant A: overlap table */

export function ProposalA() {
  const api = useCompetitorList();
  if (api.confirmed) return <Confirmed api={api} />;
  return (
    <section className="p-card" aria-label="Competitor proposal">
      <div className="p-head">
        <h2>Competitors to compare</h2>
        <button type="button" className="p-btn" onClick={api.confirm} disabled={api.list.length === 0}>
          Search prices for these {api.list.length}
        </button>
      </div>
      <p className="muted">
        Your product: {PRODUCT_DESCRIPTION} Shaded tags are the ones each competitor shares with it.
      </p>
      <div className="matrix-scroll">
        <table className="matrix p-overlap">
          <thead>
            <tr>
              <th scope="col">Competitor</th>
              {KINDS.map((k) => (
                <th key={k} scope="col">
                  {TAG_KIND_NAMES[k]}
                  <div className="p-you">You: {PRODUCT_TAGS.find((t) => t.kind === k)?.value}</div>
                </th>
              ))}
              <th scope="col">
                <span className="p-sr">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {api.list.map((p) => (
              <tr key={p.id}>
                <th scope="row">
                  <div className="value">{p.name}</div>
                  <div className="muted">{p.whatItDoes}</div>
                  {p.origin === "web" ? <WebBadge /> : null}
                </th>
                {KINDS.map((k) => {
                  const tags = p.tags.filter((t) => t.kind === k);
                  const hit = overlapsOn(p, k);
                  return (
                    <td key={k} data-label={TAG_KIND_NAMES[k]}>
                      {tags.length === 0 ? <span className="muted">Not known</span> : null}
                      {tags.map((t) => (
                        <span key={t.value} className={hit?.value === t.value ? "p-tag p-tag-hit" : "p-tag"}>
                          {hit?.value === t.value ? "✓ " : ""}
                          {t.value}
                        </span>
                      ))}
                    </td>
                  );
                })}
                <td className="p-actions">
                  <select
                    aria-label={`Replace ${p.name}`}
                    value=""
                    onChange={(e) => api.replace(p.id, e.target.value)}
                  >
                    <option value="">Replace…</option>
                    {api.spares.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name} ({overlap(s).length} shared)
                      </option>
                    ))}
                  </select>
                  <button type="button" className="p-btn-ghost" onClick={() => api.remove(p.id)}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="p-addrow">
        <select
          aria-label="Add a suggested competitor"
          value=""
          disabled={api.full}
          onChange={(e) => api.add(e.target.value)}
        >
          <option value="">
            {api.full ? `${MAX_COMPETITORS} is the most per run` : "Add a suggestion…"}
          </option>
          {api.spares.map((s) => (
            <option key={s.id} value={s.id}>
              {s.name} ({overlap(s).length} shared)
            </option>
          ))}
        </select>
        <AddByName api={api} />
      </div>
    </section>
  );
}

/* ---------------------------------------------------------------- Variant B: overlap target */

const RING_R = [0, 62, 112, 158]; // index = tags NOT shared (0 = all 3 shared → inner ring)

function positions(list: Proposal[]) {
  const byRing = new Map<number, Proposal[]>();
  for (const p of list) {
    const ring = Math.min(3, Math.max(1, 4 - overlap(p).length)); // 3 shared → 1, 0 shared → 3
    byRing.set(ring, [...(byRing.get(ring) ?? []), p]);
  }
  const out: { p: Proposal; x: number; y: number }[] = [];
  for (const [ring, ps] of byRing) {
    ps.forEach((p, i) => {
      const a = -Math.PI / 2 + (i * 2 * Math.PI) / Math.max(ps.length, 1) + ring * 0.7;
      out.push({ p, x: 180 + RING_R[ring] * Math.cos(a), y: 180 + RING_R[ring] * Math.sin(a) });
    });
  }
  return out;
}

export function ProposalB() {
  const api = useCompetitorList();
  const [selected, setSelected] = useState<string | null>("tidio");
  const [adding, setAdding] = useState(false);
  if (api.confirmed) return <Confirmed api={api} />;
  const sel = api.list.find((p) => p.id === selected) ?? null;
  return (
    <section className="p-target-wrap" aria-label="Competitor proposal">
      <div className="p-target-main p-card">
        <h2>Who is closest to you</h2>
        <p className="muted">
          The closer to the centre, the more tags a competitor shares with your product.
        </p>
        <svg viewBox="0 0 360 360" className="p-target" role="img" aria-label="Overlap map">
          {[3, 2, 1].map((r) => (
            <circle key={r} cx="180" cy="180" r={RING_R[r] + 22} className={`p-ring p-ring-${r}`} />
          ))}
          <text x="180" y="22" className="p-ring-label">
            1 or no tags shared
          </text>
          <text x="180" y="72" className="p-ring-label">
            2 shared
          </text>
          <text x="180" y="124" className="p-ring-label">
            all 3
          </text>
          <circle cx="180" cy="180" r="20" className="p-you-dot" />
          <text x="180" y="185" className="p-you-text">
            You
          </text>
          {positions(api.list).map(({ p, x, y }) => (
            <g
              key={p.id}
              role="button"
              tabIndex={0}
              aria-label={p.name}
              aria-pressed={selected === p.id}
              className={`p-node ${selected === p.id ? "p-node-sel" : ""} ${p.origin === "web" ? "p-node-web" : ""}`}
              onClick={() => setSelected(p.id)}
              onKeyDown={(e) => e.key === "Enter" && setSelected(p.id)}
            >
              <circle cx={x} cy={y} r="17" />
              <text x={x} y={y + 4}>
                {p.name.slice(0, 2)}
              </text>
              <text x={x} y={y + 31} className="p-node-name">
                {p.name}
              </text>
            </g>
          ))}
        </svg>
        <div className="p-legend">
          <span>
            <i className="p-dot" /> In the directory
          </span>
          <span>
            <i className="p-dot p-dot-web" /> Found by web search
          </span>
        </div>
      </div>

      <aside className="p-target-side">
        {sel ? (
          <div className="p-card p-detail">
            <h3>{sel.name}</h3>
            <div className="muted">{sel.website}</div>
            <p>{sel.whatItDoes}</p>
            {sel.origin === "web" ? <WebBadge /> : null}
            <h4>Why it was picked</h4>
            {sel.tags.length === 0 ? <p className="muted">You added it.</p> : null}
            {sel.tags.length > 0 && overlap(sel).length === 0 ? (
              <p className="muted">No exact tag in common; picked as a similar product.</p>
            ) : null}
            <ul className="p-why">
              {sel.tags.map((t) => {
                const hit = overlapsOn(sel, t.kind)?.value === t.value;
                return (
                  <li key={t.kind + t.value} className={hit ? "p-why-hit" : ""}>
                    <span className="muted">{TAG_KIND_NAMES[t.kind]}:</span> {t.value}{" "}
                    {hit ? <strong>shared</strong> : null}
                  </li>
                );
              })}
            </ul>
            <div className="p-detail-actions">
              <button
                type="button"
                className="p-btn-ghost"
                onClick={() => {
                  api.remove(sel.id);
                  setSelected(null);
                }}
              >
                Remove
              </button>
              <select
                aria-label={`Replace ${sel.name}`}
                value=""
                onChange={(e) => {
                  api.replace(sel.id, e.target.value);
                  setSelected(e.target.value);
                }}
              >
                <option value="">Replace with…</option>
                {api.spares.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>
        ) : (
          <div className="p-card muted">Pick a competitor on the map to see why it was picked.</div>
        )}

        <div className="p-card p-chiplist">
          <div className="p-chips">
            {api.list.map((p) => (
              <span key={p.id} className={`p-chip ${selected === p.id ? "p-chip-sel" : ""}`}>
                <button type="button" className="p-chip-name" onClick={() => setSelected(p.id)}>
                  {p.name}
                </button>
                <button
                  type="button"
                  className="p-chip-x"
                  aria-label={`Remove ${p.name}`}
                  onClick={() => api.remove(p.id)}
                >
                  ×
                </button>
              </span>
            ))}
            {!api.full ? (
              <button type="button" className="p-chip p-chip-add" onClick={() => setAdding(!adding)}>
                + Add
              </button>
            ) : null}
          </div>
          {adding && !api.full ? (
            <div className="p-addpanel">
              {api.spares.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className="p-suggest"
                  onClick={() => {
                    api.add(s.id);
                    setSelected(s.id);
                    setAdding(false);
                  }}
                >
                  {s.name} <span className="muted">{overlap(s).length} shared</span>
                </button>
              ))}
              <AddByName api={api} onDone={() => setAdding(false)} />
            </div>
          ) : null}
          <button
            type="button"
            className="p-btn p-btn-wide"
            onClick={api.confirm}
            disabled={api.list.length === 0}
          >
            Search prices for these {api.list.length}
          </button>
        </div>
      </aside>
    </section>
  );
}

/* ---------------------------------------------------------------- Variant C: direction question in chat */

function Dots({ n }: { n: number }) {
  return (
    <span className="p-dots" role="img" aria-label={`${n} of 3 tags shared`}>
      {[0, 1, 2].map((i) => (
        <i key={i} className={i < n ? "on" : ""} />
      ))}
    </span>
  );
}

export function ProposalC() {
  const api = useCompetitorList();
  const [mode, setMode] = useState<"ask" | "edit" | "other">("ask");
  const [other, setOther] = useState("");
  const [swapFor, setSwapFor] = useState<string | null>(null);
  const [sentOther, setSentOther] = useState<string | null>(null);

  return (
    <section className="p-chat" aria-label="Competitor proposal">
      <div className="p-msg p-msg-user">{PRODUCT_DESCRIPTION}</div>
      <div className="p-msg p-msg-agent">
        <div className="p-who">Main agent</div>
        <p>
          I read your product as <strong>{PRODUCT_TAGS.map((t) => t.value).join(" · ")}</strong>. These{" "}
          {api.list.length} look closest. Search their prices?
        </p>
        <ol className="p-shortlist">
          {api.list.map((p) => {
            const shared = overlap(p);
            return (
              <li key={p.id}>
                <div className="p-sl-top">
                  <span className="value">{p.name}</span>
                  <Dots n={shared.length} />
                  {mode === "edit" && !api.confirmed ? (
                    <span className="p-sl-actions">
                      <button
                        type="button"
                        className="p-btn-ghost"
                        onClick={() => setSwapFor(swapFor === p.id ? null : p.id)}
                      >
                        Swap
                      </button>
                      <button type="button" className="p-btn-ghost" onClick={() => api.remove(p.id)}>
                        Remove
                      </button>
                    </span>
                  ) : null}
                </div>
                <div className="muted">
                  {shared.length > 0
                    ? `Shares ${shared.map((t) => t.value).join(", ")}`
                    : p.tags.length === 0
                      ? "Added by you"
                      : "Shares no tags; similar product"}
                  {p.origin === "web" ? " · found by web search, not in the directory" : ""}
                </div>
                {swapFor === p.id ? (
                  <div className="p-swap">
                    {api.spares.map((s) => (
                      <button
                        key={s.id}
                        type="button"
                        className="p-suggest"
                        onClick={() => {
                          api.replace(p.id, s.id);
                          setSwapFor(null);
                        }}
                      >
                        {s.name} <Dots n={overlap(s).length} />
                      </button>
                    ))}
                  </div>
                ) : null}
              </li>
            );
          })}
        </ol>
        {mode === "edit" && !api.confirmed ? (
          <div className="p-addrow">
            <select
              aria-label="Add a suggested competitor"
              value=""
              disabled={api.full}
              onChange={(e) => api.add(e.target.value)}
            >
              <option value="">
                {api.full ? `${MAX_COMPETITORS} is the most per run` : "Add a suggestion…"}
              </option>
              {api.spares.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <AddByName api={api} />
          </div>
        ) : null}
      </div>

      {sentOther ? <div className="p-msg p-msg-user">{sentOther}</div> : null}

      {api.confirmed ? (
        <>
          <div className="p-msg p-msg-user">Yes, search these {api.list.length}</div>
          <div className="p-msg p-msg-agent">
            <div className="p-who">Main agent</div>
            <p>Reading the pricing pages of {api.list.map((p) => p.name).join(", ")} now.</p>
            <a href="#/prototype/progress?variant=A">Watch the run</a>
          </div>
        </>
      ) : (
        <div className="p-options" role="group" aria-label="Your answer">
          <button type="button" className="p-btn" onClick={api.confirm} disabled={api.list.length === 0}>
            Yes, search these {api.list.length}
          </button>
          {mode !== "edit" ? (
            <button type="button" className="p-btn-secondary" onClick={() => setMode("edit")}>
              Change the list
            </button>
          ) : null}
          {mode !== "other" ? (
            <button type="button" className="p-btn-secondary" onClick={() => setMode("other")}>
              Other
            </button>
          ) : (
            <form
              className="p-addname"
              onSubmit={(e) => {
                e.preventDefault();
                if (!other.trim()) return;
                setSentOther(other.trim());
                setOther("");
                setMode("ask");
              }}
            >
              <input
                aria-label="Your answer"
                placeholder="Tell the agent what to change"
                value={other}
                onChange={(e) => setOther(e.target.value)}
              />
              <button type="submit" className="p-btn-secondary" disabled={!other.trim()}>
                Send
              </button>
            </form>
          )}
        </div>
      )}
    </section>
  );
}

export const PROPOSAL_VARIANTS = [
  { key: "A", name: "Overlap table", Component: ProposalA },
  { key: "B", name: "Overlap map", Component: ProposalB },
  { key: "C", name: "Question in chat", Component: ProposalC },
];
