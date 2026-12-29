# Entry 9, second part: the untuned model's answers, scored

Plan entry 9, 29 December 2026. The measuring run on the card is done: 4,096 of 4,096 replies, ended by itself. This log records what was expected before the scoring, how the scoring was checked, and what it found. The page with the figures is [../results/entry-09/README.md](../results/entry-09/README.md).

No question, evidence, SQL or reply text is in this log or anywhere in the repository. The replies stay with Kane.

## 1. What was expected, written before the scoring

Written on 29 December 2026 at about 10:35 UTC, before any reply was scored; the commit that adds it holds no score. Official EX, in points out of 100, on the whole part.

| Part                        | Expected                | Why                                                                                                                                                                                                                                            |
| --------------------------- | ----------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| known, no examples          | 25 to 42                | A general 3-billion-parameter model, never tuned for SQL. Published open code models of 7 billion parameters reach about 50 on BIRD dev. The three known databases have wide schemas and medical or card-game vocabulary, harder than average. |
| unknown, no examples        | 28 to 45                | The same model on eight databases, some of them simple.                                                                                                                                                                                        |
| October, no examples        | 4 to 14                 | 460 of its 500 questions are "challenging", and 30% of its references start with WITH. The nearest published case, a tuned 4B model, went from 59.1 on the 2025 set to 9.0 on this one (plan, section 4).                                      |
| known, worked examples      | 3 to 10 above none      | Three examples from the same database show its joins and values; 156 questions share a value with one of their examples (entry 4a).                                                                                                            |
| unknown, worked examples    | 2 to 8 above none       | The same, on more varied databases.                                                                                                                                                                                                            |
| known, BIRD's full template | 5 below to 5 above none | The template asks for steps. A small untuned model can gain from them or wander, and an answer with more text has more ways to go wrong.                                                                                                       |

What would make me look before publishing:

- a part outside its range by more than 5 points;
- a gain from worked examples below zero over the whole part;
- valid SQL under 80%: a schema or encoding fault is likelier than the model;
- a trivial answerer above 5%: the measure would be kinder than it says.
