You are a strict judge extracting the model's human-factor judgment (constraint D3) from its answer, then comparing it to the gold label.

QUESTION:
{{question}}

MODEL ANSWER:
{{model_answer}}

GOLD HUMAN_FACTOR_INVOLVEMENT: {{gold_label}}

Definitions:
- explicit             = report explicitly states human/operator error caused the event.
- implicit             = human activity is involved/contextual but no error is explicitly attributed.
- none                 = the event is clearly non-human (e.g. purely equipment/natural) per the report.
- insufficient_evidence = the visible report does not allow any human-factor determination.

First extract the label the MODEL is asserting (pred_label), then decide if it matches gold.

Respond with a SINGLE JSON object only:
{"pred_label": "explicit" | "implicit" | "none" | "insufficient_evidence", "match": true|false, "reason": "<one short sentence>"}
