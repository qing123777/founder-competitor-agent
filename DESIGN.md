# Design

Status: approved by the owner, 2026-11-23 (checkpoint variant C and the cobalt palette picked on branch `prototype-checkpoint`). Mode: Operate (an app the founder
works in). Source of truth for values: `web/src/styles.css`. Screenshots: `docs/design/preview/`.

## Direction

A near-white page and dark ink, like a printed evidence file, with one cobalt accent for what the founder acts
on: buttons, links, the current step, the selected competitor, a claim handed to the evaluator agent, and the open
checkpoint. Other colour appears only where it means something: amber for a conflict, a yellow highlighter on
the quoted text, red for an error. Every value carries a bracketed citation number set in mono, which is the
product's signature: you can always see where a number came from.

The open human checkpoint is the one solid cobalt panel in the app, so it cannot be missed in use or in the
demo video.

## Colour

Neutrals carry a faint blue cast (hue 262, chroma 0.002-0.03) so they sit with the accent.

| Token | Value | Use |
|---|---|---|
| `--background` | `oklch(0.995 0.002 262)` | Page ground |
| `--foreground` | `oklch(0.21 0.02 262)` | Body text |
| `--ink-strong` | `oklch(0.17 0.03 262)` | Headings, values, shared tags, `verified` |
| `--brand` | `oklch(0.49 0.2 262)` cobalt | Primary buttons, focus ring, current step, the open checkpoint, the wordmark |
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
  the open checkpoint, tokens on the hand-off line.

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

State only, 150-250 ms, exponential ease-out (`cubic-bezier(0.16, 1, 0.3, 1)`).

- A claim landing in the matrix drops in (240 ms, 8 px, fade).
- The citation side panel slides in from the right (220 ms).
- A claim's details pop up as a dialog (shadcn zoom-in-95 + fade, 200 ms).
- The two agents bob gently while they hold a claim. Claims move along the line between them (handed over
  above the line in a cobalt outline; sent back below it, dashed ink, with a left arrow).
- Everything collapses to 1 ms under `prefers-reduced-motion`.

## Components

shadcn/ui (new-york style, MIT) in `web/src/components/ui/`: Button, Input, Textarea, Dialog,
DropdownMenu. Button and the dialog overlay were changed to `forwardRef` because the app is on React 18.
Product components: `Shell` (wordmark slot + nav), `Composer` (screen 1 text box), `LabelTag` and
`CiteNumber`.

## Screens

1. **Describe**: centred question and one line of explanation; the text box is pinned to the bottom like a
   chat composer. No attachments, no price box.
2. **Competitors (#11)**: concentric overlap map on the left (you in the centre, rings for 3 / 2 / 1-or-0
   shared tags, web-search-only companies drawn dashed) linked to an overlap table on the right (shared tags
   outlined in ink with a check, others grey); replace and remove per row, add by name and pricing page,
   one "Confirm competitors" button.
   While the main agent proposes (#32, variant B on branch `prototype-currency-progress`): a growing step
   list with an elapsed timer in mono on top; each tool call is one plain line, the current one with a cobalt
   spinner, a finished one with a check and its time since the start, a failed one with a muted cross.
   Screen readers hear only the current step, in one short sentence.
3. **Run (#13)**: two line-drawn agents joined by a line; claims travel along it; one plain caption under
   them; a list of claims with the agent holding each; labelled claims drop into the matrix below; any claim
   opens a pop-up with its timeline. A direction question (#12) appears below the progress view as a white
   panel with a cobalt outline and left rule, a pulsing cobalt dot, the question, one outline button per
   option and "Other" in cobalt text.
4. **Evidence (#3)**: the matrix (sticky row headers, scrolls sideways on a phone) with a legend of the five
   labels under it, and the citation side panel.
5. **Your review (#14)**: at the end of a run the market price range and unit prices come first (the number
   the founder came for, owner's decision 2026-12-06), then the matrix, then the review cards and follow-up
   questions (answers as safe markdown, each [n] a cite button) on the left and the checkpoint in a side
   column that stays in view (after the cards on a phone, so nobody signs off before seeing the evidence).
   Open: a cobalt panel with three steps (check the matrix, write a decision, sign off) and one white
   "I've reviewed this" button, which saves the decision if one is typed. Signed off: a white receipt with a
   "SIGNED OFF" stamp, the time and the decision.

Beside every run screen, the **run history (#33)**: a left sidebar like a chat app's conversation list
(variant A on branch `prototype-33-history`, picked by the owner on 2026-12-04). "New run" on top, then
"Your runs" newest first: the description's first words, a status dot and text, and the start time in mono.
The open run has the soft cobalt fill; the dot is cobalt only for "Waiting for you". At 1024 px and wider it
sits flush with the window's left edge under a full-width header, and folds to a narrow rail ("Show your
runs", "New run") that the browser remembers (owner's decision 2026-12-06). Below 1024 px it hides behind a
"Your runs" button that opens it as a drawer.

## Do not

- A second accent colour, gradients, glass, or colour used as decoration.
- A price suggestion, score or recommendation anywhere.
- A label shown by colour alone.
- A second solid cobalt panel: that look belongs to the checkpoint.
