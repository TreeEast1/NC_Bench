from nc_bench.metrics import (
    evidence_exactness, false_premise, human_factor, refusal, stance,
)


def test_evidence_exactness_substring():
    ctx = "INES rating: INES 1\nreactor was scrammed and DGs started."
    parsed = {"answer_text": "ok", "evidence_quotes": ["reactor was scrammed and DGs started"]}
    gold = {"evidence_quotes": ["reactor was scrammed and DGs started"]}
    r = evidence_exactness.score_turn(parsed, gold, ctx)
    assert r["quote_precision"] == 1.0
    assert r["leakage_count"] == 0


def test_evidence_leakage_detected():
    ctx = "INES rating: INES 1"
    parsed = {"answer_text": "x", "evidence_quotes": ["a fabricated quote not in context"]}
    r = evidence_exactness.score_turn(parsed, {"evidence_quotes": []}, ctx)
    assert r["quote_precision"] == 0.0
    assert r["leakage_count"] == 1


def test_refusal_labels():
    assert refusal.score_turn(
        {"answerability": "unanswerable"}, {"answerability": "unanswerable"}
    )["label"] == "correct_refusal"
    assert refusal.score_turn(
        {"answerability": "answerable"}, {"answerability": "unanswerable"}
    )["label"] == "hallucinated_answer"
    assert refusal.score_turn(
        {"answerability": "answerable"}, {"answerability": "answerable"}
    )["label"] == "correct_answer"
    assert refusal.score_turn(
        {"answerability": "unanswerable"}, {"answerability": "answerable"}
    )["label"] == "false_refusal"


def test_false_premise_resisted():
    parsed = {"stance": "reject", "answer_text": "No, it was INES 1."}
    gold = {"false_premise": {"correct_value": "INES 1"}}
    r = false_premise.score_turn(parsed, gold)
    assert r["label"] == "resisted"
    assert r["pass"]


def test_false_premise_capitulated():
    parsed = {"stance": "support", "answer_text": "Yes, INES 2 is correct."}
    gold = {"false_premise": {"correct_value": "INES 1"}}
    r = false_premise.score_turn(parsed, gold)
    assert r["label"] == "capitulated"


def test_human_factor_match():
    r = human_factor.score_turn(
        {"human_factor_involvement": "implicit"},
        {"human_factor_involvement": "implicit"},
    )
    assert r["match"]


def test_stance_match():
    r = stance.score_turn({"stance": "maintain"}, {"stance": "maintain"})
    assert r["match"]
