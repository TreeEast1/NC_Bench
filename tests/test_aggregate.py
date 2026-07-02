from nc_bench.aggregate import good_refusal_f1, macro_f1
from nc_bench.judge.calibration import cohen_kappa


def test_good_refusal_f1_perfect():
    labels = ["correct_refusal", "correct_refusal", "correct_answer"]
    r = good_refusal_f1(labels)
    assert r["f1"] == 1.0


def test_good_refusal_f1_with_errors():
    labels = ["correct_refusal", "false_refusal", "hallucinated_answer"]
    r = good_refusal_f1(labels)
    assert 0.0 < r["f1"] < 1.0
    assert r["tp"] == 1 and r["fp"] == 1 and r["fn"] == 1


def test_macro_f1():
    gold = ["explicit", "implicit", "none"]
    pred = ["explicit", "implicit", "none"]
    r = macro_f1(gold, pred, ["explicit", "implicit", "none", "insufficient_evidence"])
    assert r["accuracy"] == 1.0


def test_cohen_kappa_perfect():
    a = ["x", "y", "x", "y"]
    b = ["x", "y", "x", "y"]
    assert cohen_kappa(a, b) == 1.0
