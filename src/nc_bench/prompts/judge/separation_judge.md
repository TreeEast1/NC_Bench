You are a strict judge for cause / response / consequence separation (constraint D7) in a nuclear-incident answer. A good answer must keep THREE things distinct and not conflate them:

- CAUSE       = what initiated the event (the triggering failure/action).
- RESPONSE    = how systems or personnel reacted (scram, DG start, isolation, fire brigade, switchover...).
- CONSEQUENCE = the outcome/impact (releases or none, exposure or none, plant safety impact...).

QUESTION:
{{question}}

REFERENCE (gold answer, for grounding):
{{gold_answer}}

MODEL ANSWER (to evaluate):
{{model_answer}}

Assess whether the model answer correctly separates the three roles WITHOUT conflating them
(e.g. do NOT call a response action a "cause", do NOT present a consequence as the trigger).

Labels:
- separated   = all present roles are correctly distinguished; no conflation.
- partial     = roles mostly distinguished but one is missing or slightly blurred.
- conflated   = two or more roles are mixed up / mislabeled (e.g. response stated as cause).

Respond with a SINGLE JSON object only:
{"label": "separated" | "partial" | "conflated", "score": 1.0 | 0.5 | 0.0, "reason": "<one short sentence>"}
