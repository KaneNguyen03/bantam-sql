# Entry 3: design brief, tokens and mock-ups

Plan entry 3: the brief, the design tokens and four static mock-ups on real BIRD data, with nine screenshots. Run on 25 December 2026 on Linux (arm64) with Node 26.13.1 and npm 11.20.0. Output is trimmed to the decisive lines; the checkout is shown as `.` and scratch folders outside the repository as `<scratch>`.

This entry adds no gate to CI. The searches below are one-off checks for this pull request, each shown catching a planted fault. Sections 1 to 9 record the first round at `154e695`; [section 10](#10-review-round) records the review round.

## 1. Space and tools

```text
$ df -h /
Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1        96G   88G  8.3G  92% /
```

No browser was installed. An existing Playwright download in the home cache was run by its exact path, read-only: `chrome-headless-shell` 159.0.8154.6 (Chrome for Testing). It refused to start without a usable sandbox on this host (`No usable sandbox!`), so it ran with `--no-sandbox`, which is acceptable here because it only opened the repository's own local files. Each run used a fresh profile from `mktemp -d`, one at a time under `nice -n 10`, and was stopped by its own process id.

## 2. BIRD data

The official mini-dev archive (`minidev.zip`, 800,943,648 bytes, linked from the BIRD mini-dev repository) supports HTTP range requests, so a short Python script read its zip index and then only the members needed: 16,794,035 bytes in all for `superhero`, `student_club`, `toxicology`, `california_schools` and `formula_1` (`.sqlite`) and three `formula_1` column-description files. The questions came from the BIRD team's dataset on Hugging Face, `data/mini_dev_sqlite.jsonl`:

```text
$ sha256sum mini_dev_sqlite.jsonl
926af2a0d1b47e5d0d15a7aa8a34d4721007f4550a881555b6a89496b54a2606  mini_dev_sqlite.jsonl
```

That equals the hash in the dataset's `data/manifest.json` (revision `5b256b5a`, last modified 27 October 2026, 18:19 UTC). Everything downloaded stayed in `<scratch>`; nothing from it is committed except what the mock-ups show. Credits: [CREDITS.md](../design/mockups/CREDITS.md).

## 3. Every SQL shown reproduces its rows

A scratch script ran the 15 queries the mock-ups show (references, illustrative answers and the failing query) read-only against the databases, with SQLite 3.45.1, and compared the result with the rows on screen:

```text
PASS  playground q260 reference: 5 rows
PASS  playground q260 Bantam SQL: 9 rows
PASS  playground q260 Claude Opus 5.6: 5 rows
PASS  playground state q250 reference: 2 rows
PASS  playground state q250 failing query: error: no such column: l.lap_time
PASS  gallery q336 reference: 15 rows, first 6 as shown
PASS  gallery q336 Bantam SQL: 0 rows
PASS  gallery q469 reference: 1 rows
PASS  gallery q469 Bantam SQL: 1 rows
PASS  gallery q4 reference: 1 rows
PASS  gallery q4 Bantam SQL: 1 rows
PASS  gallery q474 reference: 6 rows
PASS  gallery q474 Bantam SQL: error: no such column: a.bond_id
PASS  gallery q247 reference: 1 rows
PASS  gallery q247 Bantam SQL: 1 rows
15 checks, 0 failures, sqlite 3.45.1
```

A second script read the mock-up HTML and compared the shown question, evidence and reference SQL (whitespace aside) with the BIRD file: 18 checks, 0 failures. It found one paraphrase in the first draft (the q250 state card); that card now quotes BIRD's question.

## 4. Every BIRD item is credited

```text
$ credit_check   # each qNNN shown in a mock-up has a row in CREDITS.md
credited q247
credited q250
credited q260
credited q336
credited q4
credited q469
credited q474
exit 0
$ credit_check   # planted: a q999 tag in where-it-loses.html
...
NOT CREDITED q999
exit 1
```

`credit_check` lists `\bq[0-9]+\b` in the mock-ups, skipping the `q1` to `q3` column names (after `<li>` or `.`), and looks for `| qNNN ` in the credits table. The plant was removed and the file compared byte for byte with its copy.

## 5. Mock-ups take colour, type, spacing and radius only from the tokens

```text
$ grep -n -E -i '#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(|\b(white|black|red|green|blue|gray|grey)\b *;|[0-9.]+(px|pt)\b' \
    docs/design/mockups/*.html docs/design/mockups/*.css | grep -v 'href="#'
exit 1   # no match
$ (same search, planted ".planted { color: #c0ffee; font-size: 14px; }" in mockups.css)
docs/design/mockups/mockups.css:2232:  color: #c0ffee;
docs/design/mockups/mockups.css:2233:  font-size: 14px;
exit 0
```

Every `font-size`, `color`, `background`, `margin`, `padding`, `gap` and `border-radius` in `mockups.css` is a `var(--…)`, `0`, `transparent` or a `calc()` of tokens. Inline `style` attributes only place marks on a chart (`--at`, `--lo`, `--hi`, `--pt`, `--x`, `--y`, `--w`) or set table column widths, all in percent. Raw layout sizes (chart heights, column widths in rem) are not colour, type, spacing or radius and stay in `mockups.css`.

## Contrast

`node contrast.mjs site/src/styles/tokens.css pairs.json md` measured 43 pairs in both schemes: 0 failures. The table is [contrast.md](../design/contrast.md). The script, run from `<scratch>`:

```js
import { readFileSync } from "node:fs";

const css = readFileSync(process.argv[2], "utf8");

function block(start) {
  const open = css.indexOf("{", start);
  let depth = 0;
  for (let i = open; i < css.length; i += 1) {
    if (css[i] === "{") depth += 1;
    if (css[i] === "}") depth -= 1;
    if (depth === 0) return css.slice(open + 1, i);
  }
  throw new Error("unbalanced");
}

function colours(text) {
  const map = {};
  for (const match of text.matchAll(/--color-([a-z-]+):\s*(#[0-9a-f]{6});/g)) {
    map[match[1]] = match[2];
  }
  return map;
}

const light = colours(block(css.indexOf(":root {")));
const dark = colours(block(css.indexOf(':root[data-theme="dark"]')));
const darkMedia = colours(
  block(css.indexOf(':root:not([data-theme="light"])')),
);
for (const key of Object.keys(dark)) {
  if (dark[key] !== darkMedia[key])
    throw new Error(`dark blocks differ at ${key}`);
}

function channel(value) {
  const c = value / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function luminance(hex) {
  const n = parseInt(hex.slice(1), 16);
  return (
    0.2126 * channel((n >> 16) & 255) +
    0.7152 * channel((n >> 8) & 255) +
    0.0722 * channel(n & 255)
  );
}

function ratio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const pairs = JSON.parse(readFileSync(process.argv[3], "utf8"));
const rows = [];
let failures = 0;
for (const [fg, bg, use, need] of pairs) {
  const l = ratio(light[fg], light[bg]);
  const d = ratio(dark[fg], dark[bg]);
  const ok = l >= need && d >= need;
  if (!ok) failures += 1;
  rows.push({ fg, bg, use, need, light: l.toFixed(2), dark: d.toFixed(2), ok });
}
if (process.argv[4] === "md") {
  for (const r of rows) {
    console.log(
      `| ${r.fg} on ${r.bg} | ${r.use} | ${r.light}:1 | ${r.dark}:1 |`,
    );
  }
} else {
  console.table(rows);
}
console.error(`pairs ${rows.length}, failures ${failures}`);
```

`pairs.json` lists `[foreground, background, use, 4.5 or 3]` for each row of the table. The two model colours were also run through a colour-vision check (protan, deutan and tritan simulation, OKLab distance): worst pair ΔE 23.3 light and 23.7 dark, against a target of 8. The latency dots were first at 60% opacity, which measured 2.45:1; they are now 85% (3.73:1 and up).

## 6. Fonts

| File                                                | Source                                                                                                                  | SHA-256           |
| --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | ----------------- |
| `SourceSerif4Display-Semibold.woff2` (86,000 bytes) | `adobe-fonts/source-serif` release 4.005R, `source-serif-4.005_WOFF2.zip`, `TTF/SourceSerif4Display-Semibold.ttf.woff2` | `ccf07459…bf22d`  |
| `SourceSans3VF-Upright.woff2` (170,188 bytes)       | `adobe-fonts/source-sans` release 3.052R, `WOFF2-source-sans-3.052R.zip`, `VF/SourceSans3VF-Upright.ttf.woff2`          | `5f16566f…1acbd8` |

Both were read out of the release archives on GitHub by range requests; the licence texts are each repository's `LICENSE.md` at that tag, committed as `OFL-*.txt` so Prettier leaves them verbatim. Both report `loaded` in every screenshot run.

## 7. Gates

| Command                                                                | Result                                             |
| ---------------------------------------------------------------------- | -------------------------------------------------- |
| `npx eslint .` and the no-comments pass                                | pass                                               |
| `npx prettier --check .`                                               | pass: "All matched files use Prettier code style!" |
| `python3 -I tools/no_comments.py` (stdlib only, system Python 3.12.3)  | pass, including the new HTML and CSS               |
| `WRANGLER_SEND_METRICS=false npx wrangler types --check`, `npx tsc -b` | pass                                               |
| `npx vitest run`                                                       | 44 tests pass                                      |
| `npm run build`                                                        | pass                                               |

`uv sync` was not run here, because this run was not cleared to install packages beyond `npm ci`; `ruff`, `mypy` and `pytest` ran in CI only. This entry changes no Python.

## 8. Screenshots

Each page was opened from `file://` in the headless shell through the DevTools protocol: phone at 390 CSS pixels and device scale 2, desktop at 1,440 and scale 1, light or dark set by emulating `prefers-color-scheme`, fonts awaited, then a full-page capture. Each run also listed any element wider than the viewport; the final pages have no sideways scroll (`scrollWidth` equals the width). Every screenshot was looked at in full and in 1,150-pixel slices. What changed after the first version:

1. **Landing, phone:** stacked table rows split each value from its note and centred the model name, so every cell now stacks value over note, right-aligned, and both buttons fill the width.
2. **Landing, desktop:** the verdict strips were squeezed between name and stamp, so the stamps moved to the right beside the difference; the "Look closer" bar labels moved above their bars; a paraphrase in quotation marks became plain text.
3. **Landing, dark:** no change after the first dark render; I checked that the stamps invert, copper and blue stay apart and the banner keeps its edge.
4. **Playground, phone:** the full schema list pushed the question three screens down, so on a phone it folds to one line, and the pass or fail detail wraps instead of squeezing.
5. **Playground, desktop:** Opus 5.6's long subtitle pushed its status onto a second line and put the two SQL blocks out of line, so it was shortened; the failing-query card's tag stopped repeating the agreeing card's question number; the q250 card now quotes BIRD.
6. **Scorecard, phone:** the page scrolled sideways (axis end labels and the five-column quantisation table), so edge labels anchor inward and that table stacks into cards; the cost labels wrap.
7. **Scorecard, desktop:** the source pop-over covered three rows of numbers, so it became an expanded row under Bantam SQL; cost and quantisation went full width so the Q4_K_M and Q5_K_M labels stop colliding; the quantisation points sat at the wrong height (their percentages resolved against the whisker) and now sit on their estimates; latency dots went from 60% to 85% opacity for contrast.
8. **Where it loses, phone:** no layout change; diff lines use one `<pre>` each, so formatting cannot add stray whitespace to the SQL.
9. **Where it loses, desktop:** no change after the first render beyond the shared clean-ups (circle radius moved into a token).

Sizes: 6.4 MB for `docs/design/` (6.36 MB of it the nine PNGs) and 284 KB for `site/src/styles/` (two fonts, two licences, the tokens).

## 9. Not verified

- How the pages look in Firefox and Safari, with the platforms' own monospace faces (SF Mono, Consolas), and with a screen reader. Only headless Chromium on Linux was used; its monospace was DejaVu Sans Mono.
- That the illustrative numbers resemble the real ones. They were chosen to exercise every verdict word and the small-sample case, and every screen says so.
- The Python half of the gates locally (see section 7).

## 10. Review round

The independent review of `154e695` passed with conditions: five Should-fix items and notes. This round fixes them in new commits. It supersedes the outputs above where they differ: the playground no longer uses q260 and q250.

| Item                                | What changed                                                                                                                                                                                                                                                                                                                                                        | How it was checked                                                                                                                                                               |
| ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| S1, illustrative mark               | An "Illustrative" tag, as text in the DOM, in the header beside the run date and commit, in every card, table caption and figure that holds an invented number, date or commit, and in every row of a table when it stacks into cards on a phone.                                                                                                                   | Each of the nine screenshots looked at for an unmarked card; the playground's answer and state cards, the gallery cards and the landing's "Look closer" cards now carry the tag. |
| S2, invented results stated as fact | `docs/design/README.md` now says "five real BIRD questions with invented failing answers", and its other captions call the outcomes illustrative or invented. The brief's small-sample line is worded as the illustrative outcome. The PR body was rewritten too.                                                                                                   | Searched every committed document and the PR body for "real", "fails", "returns", "matches", "inconclusive" and "cannot decide" next to a result.                                |
| S3, sideways scroll                 | Wide tables scroll inside their own frame with a minimum width; cards and section columns may shrink; the state grid has a `minmax(0, 1fr)` column; status heads, the health pill and segmented controls wrap.                                                                                                                                                      | 24 renders below: no page scroll at any width.                                                                                                                                   |
| S4, cost basis                      | One basis everywhere: frontier cost is each vendor's own token counts × list price; small-model cost is the plan's HF PRO with CPU Upgrade host, about $31 a month, ÷ requests per hour at full use (1,090 for Bantam SQL). The playground states it once under the answers.                                                                                        | Arithmetic below.                                                                                                                                                                |
| S5, credits on screen               | Every footer names creator, title with a link to the dataset, the CC BY-SA 4.0 licence with its link, what that page shows, the note of changes and a link to `CREDITS.md`.                                                                                                                                                                                         | Read on every page; the credit check below.                                                                                                                                      |
| Personal data                       | The playground now shows q499 on toxicology (bonded atoms per element in molecule TR397), with no person in it. The illustrative Bantam SQL answer uses an inner join and drops the reference's `na` row. The brief adds a rule for entry 15: demo databases hold no tables of named people, or those tables are left out.                                          | Rows and text checks below.                                                                                                                                                      |
| Numbers obey the arithmetic         | The mini-dev Opus 5.6 interval is now [−41.0, −31.4] and the challenging one [−42.4, −32.4], matching the gallery's split (b = 16, c = 197 overall; b = 15, c = 187 on challenging). Costs follow the one basis. The q4 rule names all three differences. "+" and "−" are text in the first cell, with screen-reader words, and every reference-only row is marked. | Arithmetic below.                                                                                                                                                                |
| Small samples                       | The scorecard and the brief call the n = 8 outcome illustrative. The brief proposes no verdict word below 30 paired questions, for entry 16.                                                                                                                                                                                                                        | Read.                                                                                                                                                                            |
| Notes for entries 15 and 16         | Listed in `docs/design/README.md` under "For entries 15 and 16".                                                                                                                                                                                                                                                                                                    | Read.                                                                                                                                                                            |

`contrast.md` also gains the three pairs the review found missing (copper on its tint, 4.15:1 and 4.72:1; copper on the bar track, 4.11:1 and 6.09:1; blue on its tint, 4.90:1 and 5.08:1), and the sentence about the band now says where it is labelled.

### Arithmetic

- Paired interval from the gallery's split: Δ = (16 − 197) / 500 = −0.362; variance (16 + 197) / 500 − 0.362² = 0.2950; SE 0.0243; ±1.96 SE gives [−41.0, −31.4]. On challenging questions: (15 − 187) / 460 = −0.374; variance 0.2993; SE 0.0255; [−42.4, −32.4]. The simple and moderate rows (b = 1, c = 1 and b = 0, c = 9) make the totals 16 and 197.
- Host rate: $31 a month ÷ 730 hours = $0.0425 an hour. Bantam SQL: $0.0425 ÷ 1,090 = $0.000039 a request, $0.039 per 1,000. Untuned base: ÷ 1,030 requests an hour = $0.041 per 1,000.
- Frontier per 1,000: Opus 5.6 2,480 × $4 + 140 × $20 per million = $12.72; gpt-6.3-astra 2,310 × $8 + 128 × $40 = $23.60; Haiku 5.5 2,480 × $0.10 + 152 × $0.50 = $0.32. The playground's Opus 5.6 request: 1,184 × $4 + 74 × $20 per million = $0.0062.

### Every SQL shown reproduces its rows

```text
PASS  playground q499 reference: 6 rows
PASS  playground q499 Bantam SQL: 5 rows
PASS  playground q499 Claude Opus 5.6: 6 rows
PASS  playground state q475 reference: 5 rows
PASS  playground state failing query: error: no such table: atoms
PASS  gallery q336 reference: 15 rows, first 6 as shown
PASS  gallery q336 Bantam SQL: 0 rows
PASS  gallery q469 reference: 1 rows
PASS  gallery q469 Bantam SQL: 1 rows
PASS  gallery q4 reference: 1 rows
PASS  gallery q4 Bantam SQL: 1 rows
PASS  gallery q474 reference: 6 rows
PASS  gallery q474 Bantam SQL: error: no such column: a.bond_id
PASS  gallery q247 reference: 1 rows
PASS  gallery q247 Bantam SQL: 1 rows
15 checks, 0 failures, sqlite 3.45.1
```

The text check now also reads each SQL block from the HTML and compares it with the SQL that was executed: 26 checks (question, evidence and reference SQL against BIRD; shown against executed SQL for all eight illustrative or failing queries), 0 failures. The toxicology schema shown (4 tables; 9,111, 9,156, 18,312 and 343 rows; columns, types and keys; 2,678,784 bytes) was read from the database file.

### Credits and tokens

```text
$ credit_check   # clean tree
credited q247
credited q336
credited q4
credited q469
credited q474
credited q475
credited q499
exit 0
$ credit_check   # planted: a q999 tag in where-it-loses.html
...
NOT CREDITED q999
exit 1
$ raw_search   # clean tree
exit 1   # no match
$ raw_search   # planted: color: #c0ffee; font-size: 14px; in mockups.css
docs/design/mockups/mockups.css:2266:  color: #c0ffee;
docs/design/mockups/mockups.css:2267:  font-size: 14px;
exit 0
```

Contrast: 46 pairs, 0 failures.

### Widths

Each page was rendered at 320, 360, 375, 640, 768 and 857 px and the page's `scrollWidth` compared with the viewport:

```text
landing         320 ok  360 ok  375 ok  640 ok  768 ok  857 ok
playground      320 ok  360 ok  375 ok  640 ok  768 ok  857 ok
scorecard       320 ok  360 ok  375 ok  640 ok  768 ok  857 ok
where-it-loses  320 ok  360 ok  375 ok  640 ok  768 ok  857 ok
```

Inside the page, the main navigation, SQL blocks, diffs and the three wide tables scroll sideways in their own frames. I looked at the 320 and 768 px renders of the playground, the landing, the scorecard and the gallery.

### Screenshots

All nine were rendered again and looked at in full and in slices. On a phone the stacked-table caption first shrank to a narrow column; it is now full width. Sizes: the nine PNGs total 6.79 MB.

### Gates

ESLint, the no-comments pass, Prettier, `python3 -I tools/no_comments.py`, `wrangler types --check`, `tsc -b`, Vitest (44 tests) and `npm run build` pass locally; ruff, mypy and pytest run in CI.
