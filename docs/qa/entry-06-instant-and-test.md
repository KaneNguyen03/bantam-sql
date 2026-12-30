# Entry 6: one instant and one test for everything laid side by side

30 December 2026, after the review of pull request 10. The planner's two decisions there held for the gate's command only. Here they move to where they hold for every result. Nobody had seen an answer of a tuned model or of a large one, and nobody had a reply of the gate's run.

## 1. The instant is the scorer's

- `execute.py` opens every database through `clock.connect`, so `now` is 2026-12-29 12:00:00 UTC in every query it runs. The process that runs the query counts in UTC, whatever the computer's zone. The gate's command lost its own patch, and still asks for `now` before each go.
- A stored result names the instant: `as_of` beside the limits. `words.load` refuses a result without it, and two results with another instant are not laid side by side.
- `agreement.py` replays BIRD's own code as of the same instant, so that a query that reads the clock cannot differ between the two only because they ran at two moments. That replay was not run again here: it needs the published answers and a GitHub runner. The stored report stands.
- **What stays:** the strict EX leaves out a question whose reference reads the clock. The instant would allow counting it, but that would move stored results, so it is not done.

**The hashes `gate.py` pins.** Two of the four moved, `clock.py` and `execute.py`. It is no new choice: the instant and the zone are the ones the plan fixed for the gate, the gate ran the same code by its patch, and the stored rows come back (section 3).

## 2. The exact test decides with the interval

- **"Beats" and "trails"** need the interval on one side of zero **and** McNemar's exact two-sided p below 0.05, compared before it is rounded (`stats.word`).
- **The pilot's rule 4.1 (a)** is the gate's rule, by the same code (`stats.sure_gain`): more won than lost, and p below 0.05. The interval is printed and decides nothing.
- Kane's limit of ten points is another rule and is as it was.

| Won | Lost | p        | The interval alone said, of 528 | Now          |
| --- | ---- | -------- | ------------------------------- | ------------ |
| 4   | 0    | 0.125    | beats                           | matches      |
| 5   | 0    | 0.0625   | beats                           | matches      |
| 6   | 0    | 0.03125  | beats                           | beats        |
| 48  | 30   | 0.053544 | beats                           | inconclusive |
| 49  | 30   | 0.042165 | beats                           | beats        |

"Matches" for 5 to 0 is the plan's rule as it stands: its interval, 0.19 to 1.89, lies within three points.

**Red first.** The new tests on the old code: 18 failed. It printed "beats" for 4 to 0, 5 to 0 and 48 to 30, let the pilot go on for 4 to 0, answered `now` with the day of the test, and laid a result without an instant beside one with it.
