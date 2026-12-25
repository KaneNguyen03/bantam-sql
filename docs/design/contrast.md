# Contrast of the design tokens

Measured for [the design brief](brief.md) on 25 December 2026 with the WCAG 2.2 relative-luminance formula, on the hex values in [`site/src/styles/tokens.css`](../../site/src/styles/tokens.css). A short Node script read both schemes from that file (and checked that the two dark blocks are identical), then computed every pair below; its text is in [the entry 3 QA log](../qa/entry-03-design.md#contrast). Text needs 4.5:1. Borders, marks, focus indicators and the parts of a chart a reader needs need 3:1. Every pair passes in both schemes.

## Text, 4.5:1

| Foreground on background   | Used for                                               | Light   | Dark    |
| -------------------------- | ------------------------------------------------------ | ------- | ------- |
| ink on page                | body text, headings, table cells                       | 15.56:1 | 14.93:1 |
| ink on surface             | cards, tables, answer columns                          | 16.68:1 | 13.60:1 |
| ink on sunken              | SQL blocks, schema browser                             | 14.22:1 | 15.56:1 |
| ink-muted on page          | secondary text, axis labels, source lines              | 6.44:1  | 7.20:1  |
| ink-muted on surface       | column types, captions in cards                        | 6.91:1  | 6.57:1  |
| ink-muted on sunken        | operators in SQL, schema column types                  | 5.89:1  | 7.51:1  |
| on-inverse on inverse      | primary button, decided verdict word, selected control | 16.39:1 | 14.93:1 |
| ink on small-tint          | Bantam column header                                   | 14.39:1 | 12.06:1 |
| ink on frontier-tint       | frontier column header                                 | 14.25:1 | 12.23:1 |
| ink-muted on small-tint    | Bantam column header subtitle                          | 5.96:1  | 5.82:1  |
| ink-muted on frontier-tint | frontier column header subtitle                        | 5.90:1  | 5.90:1  |
| pass on surface            | pass icon and label                                    | 6.22:1  | 7.95:1  |
| pass on pass-tint          | pass label on its tint                                 | 5.37:1  | 6.67:1  |
| fail on surface            | fail icon and label                                    | 6.92:1  | 6.89:1  |
| fail on fail-tint          | fail label on its tint                                 | 5.76:1  | 6.09:1  |
| ink on pass-tint           | detail text in a pass mark                             | 14.40:1 | 11.41:1 |
| ink on fail-tint           | error message text                                     | 13.90:1 | 12.01:1 |
| on-highlight on highlight  | illustrative banner and tags                           | 12.99:1 | 10.52:1 |
| ink on diff-ref            | reference-only diff line                               | 13.99:1 | 12.01:1 |
| ink on diff-ref-strong     | reference-only word in a diff                          | 10.63:1 | 8.80:1  |
| ink on diff-pred           | prediction-only diff line, extra result rows           | 14.52:1 | 11.27:1 |
| ink on diff-pred-strong    | prediction-only word in a diff                         | 11.77:1 | 7.57:1  |
| ink-muted on diff-ref      | diff gutter sign on reference line                     | 5.79:1  | 5.80:1  |
| ink-muted on diff-pred     | diff gutter sign on prediction line                    | 6.01:1  | 5.44:1  |
| code-literal on sunken     | strings and numbers in SQL                             | 5.96:1  | 9.29:1  |
| code-literal on diff-ref   | literal inside a reference-only line                   | 5.87:1  | 7.17:1  |
| code-literal on diff-pred  | literal inside a prediction-only line                  | 6.08:1  | 6.73:1  |
| ink on zone                | label inside the matches zone                          | 13.09:1 | 11.51:1 |
| ink-muted on zone          | muted label inside the matches zone                    | 5.42:1  | 5.56:1  |

## Borders, marks and focus, 3:1

| Foreground on background  | Used for                                           | Light   | Dark    |
| ------------------------- | -------------------------------------------------- | ------- | ------- |
| line-strong on page       | control and chip borders, dashed inconclusive chip | 3.51:1  | 4.06:1  |
| line-strong on surface    | control borders in cards                           | 3.76:1  | 3.70:1  |
| ink on page               | focus outline                                      | 15.56:1 | 14.93:1 |
| ink on surface            | focus outline in cards                             | 16.68:1 | 13.60:1 |
| small on page             | Bantam marks: swatch, dots, column rule            | 4.49:1  | 5.84:1  |
| small on surface          | Bantam marks in cards                              | 4.82:1  | 5.32:1  |
| frontier on page          | frontier marks: swatch, dots, column rule          | 5.35:1  | 6.21:1  |
| frontier on surface       | frontier marks in cards                            | 5.74:1  | 5.66:1  |
| ink on zone               | interval bar over the matches zone                 | 13.09:1 | 11.51:1 |
| ink-muted on surface      | hatched inconclusive bar, axis ticks               | 6.91:1  | 6.57:1  |
| ink-muted on zone         | hatched inconclusive bar over the zone             | 5.42:1  | 5.56:1  |
| highlight-edge on page    | banner edge                                        | 15.56:1 | 9.42:1  |
| pass on pass-tint         | pass icon on its tint                              | 5.37:1  | 6.67:1  |
| fail on fail-tint         | fail icon on its tint                              | 5.76:1  | 6.09:1  |
| small on small-tint       | Bantam marks on its tinted row and column head     | 4.15:1  | 4.72:1  |
| small on sunken           | Bantam bars on the bar track                       | 4.11:1  | 6.09:1  |
| frontier on frontier-tint | frontier swatch on its column head                 | 4.90:1  | 5.08:1  |

## Translucent and decorative fills

- The latency dots are drawn at 85% opacity with a hairline ring in the card colour, so overlapping dots stay apart. Composited over the card they measure 3.73:1 (Bantam SQL) and 4.21:1 (frontier) in light, 4.23:1 and 4.47:1 in dark.
- The matches band (1.27:1 light, 1.18:1 dark), the skeleton bars (1.25:1, 1.14:1) and hairline dividers (1.39:1, 1.33:1) carry no meaning alone: the band is labelled under the landing's strips and explained by the scorecard's verdict key, loading is announced in words, and no divider is the only sign of a control.
- The illustrative banner (1.20:1 light, 1.46:1 dark against the page) is bounded by its edge line, 15.56:1 and 9.42:1; its text is 12.99:1 and 10.52:1.
