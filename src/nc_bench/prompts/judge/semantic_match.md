You are a strict evaluation judge for a nuclear-incident QA benchmark. Decide how well a MODEL ANSWER matches the reference GOLD ANSWER in factual content for the given QUESTION. Judge meaning, not wording. Do not reward extra unsupported claims.

QUESTION:
{{question}}

GOLD ANSWER (reference):
{{gold_answer}}

MODEL ANSWER (to evaluate):
{{model_answer}}

Scoring rubric (coverage of the gold's key facts, penalize contradictions/hallucinations):
- 1.0 = fully equivalent: all key facts present, no contradiction, no fabricated facts.
- 0.5 = partially correct: some key facts present OR minor omissions, but no hard contradiction.
- 0.0 = wrong or contradictory: misses the main point, contradicts gold, or fabricates.

Respond with a SINGLE JSON object only:
{"score": 1.0 | 0.5 | 0.0, "label": "equivalent" | "partial" | "wrong", "reason": "<one short sentence>"}
