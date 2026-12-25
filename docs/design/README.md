# Design

Plan entry 3: the design brief, the design tokens and four static mock-ups built on real BIRD data. Entries 14, 15, 16 and 22 build the pages from them. Every accuracy, interval, verdict, latency, cost, date and commit in the mock-ups is invented, and so is every model answer and which model got a question right. Each card, table and figure that holds one is marked "Illustrative" in its own text, as is the run date in the header. The questions, evidence, schemas, reference SQL and result rows are real BIRD data.

| File                                                             | What it holds                                                                                                                                                                       |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [brief.md](brief.md)                                             | Who visits, the one visual idea and where it stops, directions considered, type, colour, spacing and motion, how numbers and verdicts are shown, SQL and diffs, states, rejections. |
| [contrast.md](contrast.md)                                       | Every colour pair the mock-ups use, measured in both schemes.                                                                                                                       |
| [`site/src/styles/tokens.css`](../../site/src/styles/tokens.css) | The tokens the site imports as they are: light and dark colour, type scale, fonts, spacing, radius, lines, sizes, shadow, motion and documented breakpoints.                        |
| [`site/src/styles/fonts/`](../../site/src/styles/fonts)          | Source Serif 4 Display Semibold and Source Sans 3 (variable) as WOFF2, each with its SIL Open Font Licence text, from Adobe's releases on GitHub (4.005R and 3.052R).               |
| [mockups/](mockups)                                              | `landing.html`, `playground.html`, `scorecard.html`, `where-it-loses.html` and `mockups.css`, plain HTML and CSS that take every colour, size, space and radius from the tokens.    |
| [mockups/CREDITS.md](mockups/CREDITS.md)                         | The BIRD Mini-Dev items, schema and rows shown, their licence, sources and the changes made.                                                                                        |

## Screenshots

Phone screenshots are 390 CSS pixels wide at twice the pixel density; desktop ones are 1,440 pixels wide. Each shows the whole page, taken in headless Chromium.

### 1. Landing, phone, light

![Landing page at 390 pixels, light scheme](screenshots/01-landing-390-light.png)

Look at whether the sentence, the yellow banner and the four illustrative verdict strips all land before the first scroll ends, and at the "Illustrative" tag on every stacked row of the table.

### 2. Landing, desktop, light

![Landing page at 1,440 pixels, light scheme](screenshots/02-landing-1440-light.png)

Look at the verdict card: "trails" and "beats" as equal ink stamps, the invented Haiku result drawn as a hatched bar crossing zero with an "inconclusive" stamp, and both question sets side by side in the table.

### 3. Landing, desktop, dark

![Landing page at 1,440 pixels, dark scheme](screenshots/03-landing-1440-dark.png)

Look at the same roles on warm near-black: stamps turn paper-coloured, copper and blue stay apart, the banner keeps its yellow edge.

### 4. Playground, phone, light

![Playground at 390 pixels, light scheme](screenshots/04-playground-390-light.png)

Look at the schema folded to one line, the two answers stacked with their sources named, and the SQL scrolling sideways rather than wrapping.

### 5. Playground, desktop, light

![Playground at 1,440 pixels, light scheme](screenshots/05-playground-1440-light.png)

Look at how a disagreement is drawn: in this invented case Bantam SQL's answer to q499 misses the reference's "na" row, shown marked "−" inside its table, while Opus 5.6's precomputed answer matches; then the six states below.

### 6. Scorecard, phone, light

![Scorecard at 390 pixels, light scheme](screenshots/06-scorecard-390-light.png)

Look at how each table row becomes a labelled card with its own "Illustrative" tag, and the open source card under Bantam SQL's illustrative 56.7%.

### 7. Scorecard, desktop, light

![Scorecard at 1,440 pixels, light scheme](screenshots/07-scorecard-1440-light.png)

Look at the verdict key, how a small sample is drawn (eight simple questions with an invented ±25-point interval), the latency dots on a log scale, the cost bars on one stated basis, and the quantisation drops against the −2 limit. All the numbers are illustrative.

### 8. Where it loses, phone, light

![Where it loses at 390 pixels, light scheme](screenshots/08-where-it-loses-390-light.png)

Look at whether each card still reads as question, diff, then the two result tables.

### 9. Where it loses, desktop, light

![Where it loses at 1,440 pixels, light scheme](screenshots/09-where-it-loses-1440-light.png)

Look at the categories as a ranked list, then five real BIRD questions with invented failing answers: a wrong filter value, ignored evidence, an off-by-one OFFSET, an unknown column with SQLite's error, and a missing column. The counts and which model got each one right are invented too.

## Not drawn

The "pending" frontier cells (before entries 17 and 18) and the method page are described in the brief but not drawn. The playground's mobile schema is shown folded by a media query; the built page folds it with `<details>`.

## For entries 15 and 16

Notes from the entry 3 review, to act on when the pages are built:

- Stacked tables switch to `display: block` on phones, which drops table semantics in Safari. Keep the semantics (ARIA table roles or a different layout).
- Every data table needs a `<caption>`; the mock-ups give one only to the tables with invented numbers.
- Below 64 rem the schema lists are hidden by CSS even inside an open `<details>`. Drive the fold with the element's own state.
- The "used by the answers" dot is explained only by a `title`. Give it visible or screen-reader text.
- Static content carries `role="alert"` or `role="status"` in the playground. Use those roles only for content that changes.
- The category list on the gallery is labelled `role="group"` "Filter by category" but is not interactive. Make it real controls or drop the role.
- The yellow banner sits outside every landmark. Put it inside one.
- The "On 0–100" range cells are empty to screen readers. Give each range a text equivalent.
- The prediction links are about 18 px tall; the target-size spacing exception applies, but larger targets are better.
- On phones a diff can hide its change off-screen (q469, for example). Scroll each diff to its first change or wrap the changed line.
- Importing `tokens.css` from `site/src/main.ts` makes `tsc -b` fail with TS2882 (side-effect import). Add `vite/client` types or link the file from `index.html`. Ship the OFL texts with `dist`, and never subset or convert the fonts (Reserved Font Name "Source").

## Opening the mock-ups

They load `../../../site/src/styles/tokens.css`, which loads the fonts beside it. Chromium opens them straight from the file system. Firefox refuses fonts from another folder on `file://` and shows the fallback faces; serve the repository root with `python3 -m http.server --bind 127.0.0.1`, which listens only on this computer, and open `docs/design/mockups/landing.html` through it.
