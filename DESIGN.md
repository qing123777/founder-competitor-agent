# Design

Status: proposed direction, 2026-11-23, awaiting the owner's approval. Mode: Operate (an app the founder
works in). Source of truth for values: `web/src/styles.css`. Screenshots: `docs/design/preview/`.

## Direction

A white page and black ink, like a printed evidence file. Emphasis comes from darker neutrals and weight, not
from colour. Colour appears only where it means something: amber for a conflict, a yellow highlighter on the
quoted text, red for an error. Every value carries a bracketed citation number set in mono, which is the
product's signature: you can always see where a number came from.

The human checkpoint is the one inverted (black) surface in the app, so it cannot be missed in use or in the
demo video.

## Colour

All neutrals are pure grey (OKLCH chroma 0). No blue anywhere, including links and focus rings.

| Token | Value | Use |
|---|---|---|
| `--background` | `oklch(1 0 0)` white | Page ground |
| `--foreground` | `oklch(0.2 0 0)` | Body text |
| `--ink-strong` | `oklch(0.14 0 0)` | Headings, values, primary buttons, the checkpoint panel, `verified` |
| `--primary` | `oklch(0.2 0 0)` | shadcn primary (buttons) |
| `--muted` / `--secondary` | `oklch(0.975 0 0)` / `oklch(0.965 0 0)` | Row headers, saved page, quiet fills |
| `--muted-foreground` | `oklch(0.47 0 0)` | Secondary text (about 6:1 on white) |
| `--border` / `--input` / `--line-strong` | `oklch(0.91 / 0.86 / 0.78 0 0)` | Hairlines, inputs, dashed outlines |
| `--conflict` / `--conflict-tint` | `oklch(0.47 0.11 65)` / `oklch(0.96 0.04 85)` | The `conflicting` label only |
| `--highlight` / `--highlight-edge` | `oklch(0.92 0.12 95)` / `oklch(0.7 0.14 85)` | The quote on our saved page |
| `--destructive` | `oklch(0.5 0.17 27)` | Errors, a failed check |

Light only, as the brief asks for a white background. Text selection is ink on white inverted; links are ink
with a grey underline.

## Type

- **Public Sans** (variable, self-hosted via `@fontsource-variable/public-sans`) for all UI. A plain
  public-sector face: reads as reliable, not as a brand.
- **JetBrains Mono** (variable, self-hosted) only for data: citation numbers, timestamps, dates, URLs, counts.
- Fixed rem scale, ratio about 1.15: 11 / 12 / 13 / 14 (body) / 15 / 16 / 18 / 20 / 24 px. Headings
  semibold with slight negative tracking; values in the matrix semibold ink. Tabular numerals on by default.

## Spacing, radius, depth

- 4 px grid; groups at 4-8 px, sections at 32-40 px, more space above a heading than below.
- Content width 1152 px (`max-w-6xl`); prose capped at 52-70ch.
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
  above the line, solid; sent back below it, dashed, with a left arrow).
- Everything collapses to 1 ms under `prefers-reduced-motion`.

## Components

shadcn/ui (new-york style, MIT) in `web/src/components/ui/`: Button, Input, Textarea, Dialog,
DropdownMenu. Button and the dialog overlay were changed to `forwardRef` because the app is on React 18.
Product components: `Shell` (wordmark slot + nav), `Composer` (screen 1 text box), `LabelTag` and
`CiteNumber`.

## Screens

1. **Describe**: centred question and one line of explanation; the text box is pinned to the bottom like a
   chat composer. No attachments, no price box. (The live app still has one competitor URL field until #11
   replaces it.)
2. **Competitors (#11)**: concentric overlap map on the left (you in the centre, rings for 3 / 2 / 1-or-0
   shared tags, web-search-only companies drawn dashed) linked to an overlap table on the right (shared tags
   outlined with a check, others grey); replace and remove per row, add a suggestion or by name, one
   "Confirm N competitors" button.
3. **Run (#13)**: two line-drawn agents joined by a line; claims travel along it; one plain caption under
   them; labelled claims drop into the matrix below; any claim opens a pop-up with its timeline.
4. **Evidence (#3)**: the matrix (sticky row headers, scrolls sideways on a phone) and the citation side
   panel.
5. **Your review (#14)**: follow-up questions as a plain Q&A list, then the checkpoint: open, a black panel
   with white text and a white "I've reviewed this" button; done, a white receipt with a 2 px ink border,
   the time and the decision.

## Do not

- Blue, gradients, glass, or colour used as decoration.
- A price suggestion, score or recommendation anywhere.
- A label shown by colour alone.
- A second inverted (black) panel: that look belongs to the checkpoint.
