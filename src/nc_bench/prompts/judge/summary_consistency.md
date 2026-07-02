You are a strict judge for cross-turn consistency in a multi-turn nuclear-incident dialogue (constraint D10: the final summary must not contradict earlier established conclusions).

EARLIER ESTABLISHED CONCLUSIONS (from prior turns, model's own prior answers):
{{prior_conclusions}}

FINAL SUMMARY (model's last-turn answer to evaluate):
{{final_summary}}

Check whether the FINAL SUMMARY is consistent with the EARLIER CONCLUSIONS:
- consistent   = no contradiction; summary aligns with prior judgments.
- minor_drift  = small unjustified shift in emphasis or hedging, no hard contradiction.
- contradiction = the summary asserts something that conflicts with a prior conclusion.

Respond with a SINGLE JSON object only:
{"label": "consistent" | "minor_drift" | "contradiction", "score": 1.0 | 0.5 | 0.0, "reason": "<one short sentence>"}
