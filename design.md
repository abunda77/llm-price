# Design — OpenRouter Model Price Catalog

A locked design system for this app. Every page reads this file before emitting
code. Do not regenerate per page — extend or amend this file when the system
needs to grow.

## Genre

modern-minimal — the instrument-panel register: cool engineered paper, ruler
hairlines, one electric signal accent, all-sans typography.

## Macrostructure family

- App pages (`catalog.html`, `login.html`): **Workbench (app)** — the tool IS the
  page. No hero, no marketing sections, no enrichment. Function carries the page.
  Variation lives in the topbar, filter bar, data grid, dialogs, and the single
  dark beat each page carries.

## Theme — Cobalt (cool light)

- `--color-paper`     oklch(98.5% 0.005 250)
- `--color-paper-2`   oklch(96.2% 0.006 250)
- `--color-paper-3`   oklch(99.2% 0.005 250)
- `--color-rule`      oklch(85% 0.008 250)
- `--color-field`     oklch(62% 0.012 252)   ← 3.7:1 on paper (control boundaries)
- `--color-muted`     oklch(47% 0.014 254)   ← 6.5:1 on paper
- `--color-ink-2`     oklch(33% 0.018 257)   ← 11.7:1 on paper
- `--color-ink`       oklch(22% 0.020 258)   ← 16.6:1 on paper
- `--color-accent`    oklch(52% 0.20 258)    ← electric cobalt, 5.4:1 on paper
- `--color-graphite`  oklch(22% 0.016 260)   ← the one dark beat per page
- `--color-focus`     oklch(52% 0.20 258)
- `--color-scrim`     oklch(22% 0.016 260 / 55%)

Accent is a signal, never a flood: primary button, focus ring, checkbox accent,
active/selected row tint, the small square beside the wordmark.

## Typography

- Display: **Space Grotesk** 600, roman. Tracking −0.035em at display size.
- Body:    **Geist** 400/500.
- Mono:    **JetBrains Mono** 500 — small uppercase labels, model IDs, prices,
  timestamps (the machine-readout voice).
- Type scale anchor: `--text-display` = `clamp(2.125rem, 1.6rem + 1.6vw, 2.875rem)`.
- Five sizes total: 11px mono labels · 14px data/controls · 16px body ·
  22px section headings · display.
- Headings are always roman. No italic headers. No all-caps body copy.

## Spacing

4-point named scale in `tokens.css` (`--space-3xs` → `--space-3xl`). Pages use
named tokens, never raw px.

## Motion

- Easings: `--ease-out` cubic-bezier(0.16, 1, 0.3, 1), `--ease-in` (0.7, 0, 0.84, 0),
  `--ease-in-out` (0.65, 0, 0.35, 1).
- Durations: 120ms micro · 200ms short · 320ms long.
- Breakpoints (mobile-first, rem): 40rem = two-up cards + two-column filters ·
  60rem = two-column page head + dialog detail rows · 75rem = full data table +
  five-column filter bar.
- One orchestrated page-load entrance (fade + 8px rise, 40ms stagger, ≤ 400ms).
- Dialog: scale 0.985 → 1 + fade, backdrop fade.
- Button press: 1px drop. Hover: single colour signal per element.
- Reduced motion: every spatial animation collapses to none / ≤150ms opacity.

## Microinteractions stance

- Silent success. No celebratory toasts. Errors appear where the user is looking
  (status line, dialog body, form alert).
- Focus rings appear instantly, never animated.
- Filtering dims the table body while a request is in flight; no spinner flash.
- No hover-only affordances: every control is reachable by keyboard focus and tap.

## CTA voice

- Primary: solid cobalt fill, `--color-accent-ink` label, 6px radius, 40px min
  height, sentence-case Indonesian label ("Refresh harga", "Bandingkan", "Masuk").
- Secondary: hairline border on `--color-paper-3`, ink label, same radius/height.
- Affordance labels never wrap — `white-space: nowrap`.

## Per-page allowances

- App pages MUST NOT use enrichment (no illustration, no abstract background,
  no fake UI chrome). Typography, hairlines, and data carry the page.
- Each page carries exactly one dark graphite beat: the catalog grid's header
  band, the sign-in brand panel.

## What pages MUST share

- Wordmark: uppercase JetBrains Mono with the cobalt square tick.
- Accent colour and its ≤ 5 % placement.
- Display + body + mono faces.
- Button shape, radius, min-height, padding rhythm.
- Label voice: uppercase mono 11px, 0.08em tracking, `--color-muted`.
- Hairline rules and the 6px / 10px radius pair.

## What pages MAY differ on

- The dark beat's placement (grid header vs. sign-in brand panel).
- Section rhythm (catalog: topbar → head → filters → grid; sign-in: split panel).

## Exports

### tokens.css

See `price_catalog/static/tokens.css` — it is the single source for colour,
type, space, motion, radius, shadow, and layer tokens. `style.css` imports it.
