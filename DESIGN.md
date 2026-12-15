# Design

Status: approved by the owner, 2026-11-23; final sign-off removed and competitor confirmation established as the checkpoint on 2026-12-10. Mode: Operate (an app the founder
works in). Source of truth for values: `web/src/styles.css`. Screenshots: `docs/design/preview/`.

## Direction

A near-white page and dark ink, like a printed evidence file, with one cobalt accent for what the founder acts
on: buttons, links, the current step, the selected competitor, and a claim handed to the evaluator agent.
Other colour appears only where it means something: amber for a conflict, a yellow highlighter on
the quoted text, red for an error. Every value carries a bracketed citation number set in mono, which is the
product's signature: you can always see where a number came from.

The competitor proposal is the human checkpoint. Its confirmation action and editable list must be obvious
in use and in the demo video.

## Colour

Neutrals carry a faint blue cast (hue 262, chroma 0.002-0.03) so they sit with the accent.

| Token | Value | Use |
|---|---|---|
| `--background` | `oklch(0.995 0.002 262)` | Page ground |
| `--foreground` | `oklch(0.21 0.02 262)` | Body text |
| `--ink-strong` | `oklch(0.17 0.03 262)` | Headings, values, shared tags, `verified` |
| `--brand` | `oklch(0.49 0.2 262)` cobalt | Primary buttons, focus ring, current step, the wordmark |
| `--brand-ink` / `--brand-soft` | `oklch(0.42 0.18 262)` / `oklch(0.965 0.02 262)` | Links and selected text; selected rows |
| `--primary` / `--ring` | `var(--brand)` | shadcn primary (buttons) and focus |
| `--muted` / `--secondary` | `oklch(0.975 0.006 262)` / `oklch(0.962 0.008 262)` | Row headers, saved page, quiet fills |
| `--muted-foreground` | `oklch(0.47 0.03 262)` | Secondary text |
| `--border` / `--input` / `--line-strong` | `oklch(0.91 / 0.86 / 0.78, chroma 0.01-0.015, hue 262)` | Hairlines, inputs, dashed outlines |
| `--conflict` / `--conflict-tint` | `oklch(0.47 0.11 65)` / `oklch(0.96 0.04 85)` | The `conflicting` label only |
| `--highlight` / `--highlight-edge` | `oklch(0.92 0.12 95)` / `oklch(0.7 0.14 85)` | The quote on our saved page |
| `--destructive` | `oklch(0.5 0.17 27)` | Errors, a failed check |

Light only, as the brief asks for a white background (no dark theme). Text selection is cobalt with white
text; links are cobalt ink with a soft underline.

## Type

- **Public Sans** (variable, self-hosted via `@fontsource-variable/public-sans`) for all UI. A plain
  public-sector face: reads as reliable, not as a brand.
- **JetBrains Mono** (variable, self-hosted) only for data: citation numbers, timestamps, dates, URLs, counts.
- Fixed rem scale, ratio about 1.15: 11 / 12 / 13 / 14 / 15 (body) / 16 / 18 / 20 / 24 px. Headings
  semibold with slight negative tracking; values in the matrix semibold ink. Tabular numerals on by default.

## Spacing, radius, depth

- 4 px grid; groups at 4-8 px, sections at 32-40 px, more space above a heading than below.
- Content width up to 1440 px with 16 / 32 / 48 px gutters; prose capped at 52-70ch. Body text 15 px.
- Radius: 4 px labels and tags (stamp-like), 6 px controls, 8 px panels, 12 px the composer.
- Hairline borders carry structure. Shadows only on things that float: the composer, the side panel, pop-ups,
  and fact slips on the run's pipeline stage.

## The five labels

Each label differs in fill, border and icon, and shows its name as text, so it works in greyscale and for a
screen reader (`web/src/components/LabelTag.tsx`).

| Label | Treatment | Icon (lucide) |
|---|---|---|
| verified | Solid ink fill, white text | `Check` |
| company-claimed | White, solid ink outline | `Quote` |
| outdated | Grey fill, grey text, and the value is struck through | `History` |
| conflicting | Amber tint, amber outline and text | `Split` |
| unknown | White, dashed grey outline | `CircleHelp` |
| (checking) | Thin grey outline, spinning icon | `Loader` |

## Motion

State only. By default 150-250 ms with the exponential ease-out token `--ease-out`
(`cubic-bezier(0.16, 1, 0.3, 1)`).

- A claim landing in the matrix drops in (240 ms, 8 px, fade).
- The citation side panel slides in from the right (220 ms).
- On the run's pipeline stage (#41): a new fact slip pops in (240 ms); a changed line of text fades in
  (240 ms).
- A follow-up answer (#42): three dots bounce one after another (1.1 s loop, 150 ms apart) while it is
  written and checked; the checked answer then appears a word every 28 ms, and the "Checked" tag fades in.
- The usage card's chevron turns as it opens (200 ms), and so does the folded "Found competitors" line's.
- What is working right now (loops while it lasts): light circles the current competitor card's border
  (2.4 s), sweeps its current bar (1.3 s), and shimmers over a busy agent's words and the current proposal
  step (2.2 s). Each row of the proposal's steps counts its own time; a thinking row covers the time between
  tool calls.

Longer motions, each on the run page only, and why:

| Motion | Duration, easing | Why it is longer |
|---|---|---|
| A fact slip's long glide between stations (over 140 px; FLIP, `web/src/useGlide.ts`): it lifts (scale 1.045, a deeper shadow) half-way and settles | 1290 ms, `--ease-glide` | The eye has to follow one fact across the screen |
| Short glides: neighbours closing a gap, a fact fading into its cell of the small table | 774 ms, `--ease-glide` | Matches the long glide so moves read as one |
| A label stamped onto a slip (from scale 2.2, ending tilted 3°) | 420 ms, `--ease-out` | The stamp is the evaluator agent's verdict landing |
| The evaluator agent's hop when it stamps a label | 550 ms, `--ease-glide` | Ties the stamp to who made it |
| Step bars and the current competitor card's border changing colour | 500 ms transition | A calm change of step, not a flash |
| The run ends while the page is open: a "Wrapping up your results…" bar fills, then the stage fades and slides up, then the "Your results are ready" banner slides in from above (`web/src/RunProgress.tsx`) | 2.6 s fill, 650 ms fold, 750 ms entry | The last facts land before the stage goes, and the results read as an arrival |

`--ease-glide` (`cubic-bezier(0.22, 1, 0.36, 1)`) is a softer ease-out, for these longer moves.

The agents' faces (`AgentAvatar`): both blink once every few seconds (5.5 s, a brief closing of the eyes)
as a quiet sign of life, busy or not. Only while that agent is busy do the other loops run: its cobalt ring,
the main agent's eyes looking left and right (2.8 s loop), the evaluator agent's peering (2.4 s loop), and a
faster blink (3.2 s).

Everything collapses to 1 ms under `prefers-reduced-motion`: the faces stay still, slips do not glide, a
follow-up answer shows whole at once, a finished run shows its results banner at once, and the running light is off (the current card keeps a plain cobalt
border).

## Components

shadcn/ui (new-york style, MIT) in `web/src/components/ui/`: Button, Input, Textarea, Dialog,
DropdownMenu. Button and the dialog overlay were changed to `forwardRef` because the app is on React 18.
Product components: `Shell` (wordmark slot + nav), `Composer` (screen 1 text box), `LabelTag` and
`CiteNumber`, `AgentAvatar` (the agents' faces: white, ink outline; the main agent with dot eyes and a smile,
the evaluator agent with round glasses and a flat mouth).

## Screens

1. **Describe**: centred question and one line of explanation; the text box is pinned to the bottom like a
   chat composer. No attachments, no price box. A muted line under the explanation says "For AI agent products
   only." A product that is clearly not one gets the out-of-scope result in place of screen 2: the heading
   "Outside what I cover", one plain note, and a "Start a new run" link. No competitor search starts.
2. **Competitors (#11)**: concentric overlap map on the left (you in the centre, rings for 3 / 2 / 1-or-0
   shared tags; dots solid, dashed only for a competitor the founder added; no legend) linked to an overlap
   table on the right (shared tags outlined in ink with a check, others grey; the founder's tags under each
   column header, or one line under the intro on a phone). One intro sentence says the tags are the model's
   reading, not checked. Per row: Replace opens a panel under that row (candidates, each "Use instead of
   <name>", then "Or your own" name and pricing page) and Remove. Below the table, only while fewer than 3
   are listed: "More candidates" (each "Add") and the add form; at 3, one line says to use Replace. "More
   candidates" first shows the stored ones without a search, and searches the web again only when none are
   left ("No more candidates found." when that adds nothing). At most 3 can be confirmed. A failed confirm
   or search shows in red under its own button, in plain words.
   While the main agent proposes (#32, variant B on branch `prototype-currency-progress`): a growing step
   list with an elapsed timer in mono on top; each tool call is one plain line, the current one with a cobalt
   spinner, a finished one with a check and its time since the start, a failed one with a muted cross.
   Screen readers hear only the current step, in one short sentence.
3. **Run (#13, #41)**: a pipeline (variant C on branch `prototype-agent-handoff`, picked by the owner on
   2026-12-06). On top a "now" line: each agent's face and what it does now in plain words, and the elapsed
   time in mono, counted in the browser from the search's first step. Then one card per confirmed competitor:
   its name, "n/m checked" in mono, four bars (Finding the page, Reading, Checking facts, Done; done steps
   ink, the current one cobalt) and the step's name; the competitor being worked on has a cobalt border.
   Then three stations: "1. Finds facts" (the main agent's tray of fact slips, the newest 4), "2. Checks
   each one" (a dashed desk with the slips being checked, at most 3, and the line waiting, at most 3, each
   with "+N more"), and "3. Your evidence table" (a small grid: the matrix's row kinds that have a fact by
   the confirmed competitors; at most 2 facts a cell). Arrows between them count facts handed, sent back
   and landed. A slip shows company · plan, the fact, the value, then its label stamped on; a sent-back slip
   is dashed and shows the evaluator agent's reason, and goes back to the tray. A slip or a cell opens the
   citation panel. A card says Done only once that competitor's search has ended (the server says so); one
   the run's limits skipped says "Not checked:" and why; one not started shows no count. When the run
   ends while the page is open, a "Wrapping up your results…" bar fills (2.6 s) so the last facts land, the
   stage fades and slides up, and a "Your results are ready · N facts checked in m:ss" banner slides in
   (m:ss counted from the same start as the live timer to the run's real end; a run already finished shows
   the banner at once) with a "See your results" button that scrolls to the full matrix below (it switches the review to "Prices + all facts" first). Under the live stage (and under
   the proposal while the founder confirms; at the very end of a finished run, below the follow-ups), the
   **usage card (#43, variant A)**: a `<details>` closed by default, one line "Usage · N model
   calls · Nk tokens · N tool calls · m:ss" with a cobalt chevron and mono numbers; open, three small tables
   side by side (one column below 768 px): Models (name, calls, tokens in, tokens out), Tools (name, calls) and
   Outside services (searches, pages fetched, through Scrapfly, Wayback copies, NLI checks, exchange-rate
   calls), then "All on free tiers. Saved with the run." The numbers move while the run goes on (the page reads
   the run every second) and after each follow-up. It shows once the run has used anything, in every state
   (waiting for the founder, failed, done). Its m:ss is the same span as the live timer and the results banner
   (from the search's first step, or the run's start before any, to the run's end), counted in the browser
   so it never jumps back. Screen readers hear one line, the
   current step in plain words. Below 1280 px the stations stack, with the arrows pointing down; the small
   table scrolls inside its station on a phone. A direction question (#12) appears above the progress view
   as a white panel with a cobalt outline and left rule, a pulsing cobalt dot, the question, one outline
   button per option and "Other" in cobalt text.
4. **Evidence (#3, #44)**: the matrix (owner's decision 2026-12-06: keep the table, trim the content). A cell
   shows value, cite and label; the reason, the founder's pick and replaced values open inline from the label
   (a button with a chevron). "Not found" is a light dash. Above it, "Everything" / "Needs attention" (not
   verified; a replaced outdated value does not count) with a count, remembered by the browser. "3 of 4
   found" (mono) per row, hidden while filtered. Header row and row names stick inside a frame 80% of the
   window high. Below 768 px, one card per competitor. Legend under it; cites open the citation panel.
5. **Your review (#14)**: at the end of a run "What your competitors charge" comes first (owner's decision
   2026-12-15, prototype branch `prototype-competitor-prices`): one block per competitor, side by side on a
   wide screen, stacked on a phone. Each block says how the competitor charges ("Per user, monthly or
   yearly"), links its pricing page, and lists its plans from free to custom, each price as the page lists
   it with its citation; a price that is not verified shows its label, a verified one shows none. Under the
   blocks, "Compared by unit" shows a unit's range and table only when two or more competitors have a
   verified price in it (units that mean the same, such as "user" and "user per month", are merged), with
   the currency dropdown; otherwise one line says nothing is ranked. Then the matrix, then editable review
   cards and follow-up questions (answers as safe markdown, each [n] a cite button). Competitor
   confirmation earlier in the workflow is the human checkpoint; this screen has no final sign-off section.
   A small two-way switch in the prices' header, "Prices only" / "Prices + all facts", remembered by the
   browser (it opens on "Prices only"). "Prices + all facts" adds the full evidence matrix between the
   prices and review cards.
   The citation side panel puts what matters first: the fact, its label and reason; the page's lines around
   the quote with the quote highlighted, a live link, and one line on the source. "How it was checked" and
   "Our saved copy of the page" are folded until opened. The control uses text
   and `aria-pressed`, not colour alone. A failed answer to a direction question shows under that question.
   A follow-up (#42, variant A: check first, then type out): the server writes the whole answer and runs the
   no-price check before sending anything, so while it does the question joins the list with a "Writing and
   checking the answer…" row and three bouncing cobalt dots. The checked answer is then typed out word by
   word (28 ms a word): the rendered markdown is drawn once and each word appears in its place, bold, tables
   and cite buttons included (so nothing below it moves), and it ends with a
   small grey "Checked: no price advice" tag (none on the no-price pointer that replaced an answer).
   Answers loaded with the run, and every answer under reduced motion, show at once. Screen readers hear the
   wait, then the whole answer once from a status line; the growing text is hidden from them.

Beside every run screen, the **run history (#33)**: a left sidebar like a chat app's conversation list
(variant A on branch `prototype-33-history`, picked by the owner on 2026-12-04). "New run" on top, then
"Your runs" newest first: the description's first words, a status dot and text, and the start time in mono.
The open run has the soft cobalt fill; the dot is cobalt only for "Waiting for you". At 1024 px and wider it
sits flush with the window's left edge under a full-width header, and folds to a narrow rail ("Show your
runs", "New run") that the browser remembers (owner's decision 2026-12-06). Below 1024 px it hides behind a
"Your runs" button that opens it as a drawer.

## Do not

- A second accent colour, gradients, glass, or colour used as decoration. One exception: the three running-light
  effects (orbit, sweep, shimmer). They show state only, on the live items only (several competitors can be
  live at once), and are off under reduced motion. The Scout logo (`web/public/scout-logo.svg`, an owl with a
  magnifying glass) keeps its own brown and cream; those colours stay in the logo and never style the UI.
- A price suggestion, score or recommendation anywhere.
- A label shown by colour alone.
- Large solid cobalt panels used as decoration.
