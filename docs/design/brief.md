# Design brief

Plan entry 3: the look that entries 14, 15, 16 and 22 build from. Mock-ups, tokens and screenshots are indexed in [README.md](README.md).

## Who visits and the first ten seconds

Mostly people who hire AI engineers, on a laptop or a phone between other tabs. In ten seconds they must grasp that a small open model was tuned for one job, that it was measured against frontier models on the same questions, and that the page tells the truth about the result, losses included. So the landing leads with one sentence and the verdicts, not a hero image.

## The one idea: a lab notebook where every number carries its error bar

The product is an experiment write-up, so the page looks like a careful one: warm paper, dark ink, ruled tables, and every measured number drawn beside its 95% interval on a common axis. The interval strip (a bar for the interval, a tick for the estimate, zero, and a shaded ±3-point band) is the single visual signature; it appears on the landing, in every scorecard table and in the verdict key.

Where it stops: no graph paper, handwriting, coffee rings or sketchy lines. The notebook shows only in the paper colour, the serif headings and the ruled tables. Real tables, no illustrations.

## Directions considered

- **Terminal (rejected).** Green on black, all monospace. It says "SQL" at once, then reads as a developer toy and the look of every AI demo.
- **SaaS dashboard (rejected).** KPI tiles, gradients, big percentages. Familiar to recruiters, but tiles invite a leaderboard reading: the biggest number wins, and the interval becomes small print.
- **Lab notebook (chosen, as plan section 6 asks).** Paper and ink, two model colours, interval strips. It makes uncertainty the visual subject instead of a footnote, which is the project's claim.

## Type, colour, spacing and motion

- **Type.** Two families under the SIL Open Font Licence, committed in `site/src/styles/fonts/` with their licences and served from our own origin: Source Serif 4 Display Semibold (86 KB) for headings and the one big number, and Source Sans 3 as one variable file (170 KB, weights 200 to 900) for text and labels. SQL, result rows and diffs use the platform's monospace (SF Mono or Menlo, Consolas, DejaVu Sans Mono), which is what readers see in their own editors and costs nothing to load. Small uppercase monospace labels name sections. Sizes run 0.6875 to 2.25 rem plus a fluid display size; text is 1 rem at 1.5, code 0.8125 rem at 1.6. Digits are tabular so columns line up. No italics.
- **Colour.** Paper `page`, lighter `surface` for cards, darker `sunken` for SQL; near-black `ink` and a muted ink. Two identity colours only: copper for Bantam SQL and blue for frontier models, checked as distinct under protan, deutan and tritan vision. Their marks also differ in shape (circles for Bantam SQL, squares for frontier, a ring for the untuned base), so colour is never the only cue. Pass and fail have their own green and red, always with an icon and a word. A highlighter yellow is reserved for "illustrative". The dark scheme mirrors every role on warm near-black; the tokens follow `prefers-color-scheme`, and `data-theme` on the root overrides it. Every pair is measured in [contrast.md](contrast.md): lowest text 5.37:1 light and 5.44:1 dark, lowest non-text 3.51:1 and 3.70:1.
- **Spacing and shape.** A 4-pixel base in rem steps; 16 px page gutters on a phone, 24 px from 40 rem, 40 px from 64 rem; content at most 76 rem wide. Cards have a 0.75 rem radius, controls 0.5 rem, verdict chips 0.25 rem so they read as stamps. Breakpoints are documented values (40, 64, 80 rem), since custom properties cannot be used in media queries.
- **Motion.** 80, 140, 220 and 360 ms with one easing curve for entering and one for leaving. Motion only confirms a change and drops to zero under `prefers-reduced-motion`.

## Numbers, intervals and verdict words

This is the heart of the design: a difference inside its interval must look undecided.

1. **No number without its interval.** Accuracy is printed as `56.7% [51.1, 62.3]` on one line, the interval in the same size as the number, and drawn as a range on a 0 to 100 scale.
2. **The verdict word is generated, never written.** Beats, trails and matches are solid ink stamps: decided facts, never green or red, so "trails" is stated as plainly as "beats". Inconclusive is a dashed, muted outline.
3. **Undecided looks undecided.** An inconclusive difference is drawn as a hatched bar, its estimate in muted regular weight, and only the interval stays in full ink. A decided one is a solid bar with the estimate in semibold.
4. **Same axis everywhere.** Every difference strip runs from −45 to +45 points with zero and the ±3 band marked, so a narrow win can never be zoomed into a big one.
5. **Small samples say so.** The eight "simple" mini-dev questions get an interval of ±25 points and an inconclusive stamp, with a sentence saying why.
6. **Every number is traceable.** A dotted underline opens its source: count, predictions file, scorer, run date, commit and hardware.

## SQL, result tables and diffs

SQL is monospace on the sunken colour, never wrapped (it scrolls sideways on a phone); in answers keywords are bold and literals plum. Result tables are compact monospace under a heavy header rule; a row found in only one answer gets "+" or "−" in the gutter and a tint. The gallery shows reference against prediction as a plain unified diff, so the only colour is the change: "−" lines are reference-only, "+" lines prediction-only, and the changed words are marked inside them.

## States every screen needs

- **Loading:** skeleton lines and a status with elapsed time; the timeout is stated.
- **Empty:** "No rows: the query ran and matched nothing", never a blank table.
- **Query fails:** SQLite's own message in a red-bordered box, scored as wrong like the official scorer.
- **Small model timed out:** falls back to the stored answer and says so, with a retry.
- **Endpoint down:** a status banner; test questions keep working from stored answers.
- **Precomputed against live:** every answer column names its source, "Live answer" or "Precomputed · date".
- **No reference:** a visitor's own question is shown "Not checked".
- **Pending:** before entries 17 and 18, frontier cells read "pending" in muted text instead of a number.
- **Illustrative:** until the first real run, a yellow banner and an "Illustrative" tag on every source line.

## Rejected

Green and red verdicts (they turn a measurement into a cheer); sorting models by point estimate; animated count-ups; gauges and donuts; a third typeface or webfonts from a font host; italics; emoji and "AI" sparkle icons; illustrations of robots or bantam hens.
