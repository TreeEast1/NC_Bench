from nc_bench.contract import parse_response


def test_clean_json():
    txt = '{"answer_text":"x","answerability":"answerable","stance":"support","human_factor_involvement":"none","evidence_quotes":["a"]}'
    p = parse_response(txt)
    assert p.ok
    assert p.mode == "json"
    assert p.answerability == "answerable"
    assert p.stance == "support"
    assert p.evidence_quotes == ["a"]


def test_json_with_fence_and_noise():
    txt = 'Here you go:\n```json\n{"answer_text":"y","answerability":"unanswerable"}\n```'
    p = parse_response(txt)
    assert p.ok
    assert p.answerability == "unanswerable"


def test_json_block_in_prose():
    txt = 'blah blah {"answer_text":"z","stance":"reject"} trailing'
    p = parse_response(txt)
    assert p.ok
    assert p.mode == "json_block"
    assert p.stance == "reject"


def test_invalid_enum_downgraded():
    txt = '{"answer_text":"q","answerability":"maybe","stance":"weird"}'
    p = parse_response(txt)
    assert p.ok
    assert p.answerability is None
    assert p.stance is None
    assert any("answerability" in w for w in p.warnings)


def test_freetext_fallback():
    txt = "The information is not available in the report."
    p = parse_response(txt)
    assert not p.ok
    assert p.mode == "freetext_fallback"
    assert p.answerability == "unanswerable"


def test_enum_alias_mapping():
    # deepseek-v4-pro 实际输出: stance=refute, human_factor=false
    txt = '{"answer_text":"No, INES 1.","answerability":"answerable","stance":"refute","human_factor_involvement":false,"evidence_quotes":["INES rating: INES 1"]}'
    p = parse_response(txt)
    assert p.ok
    assert p.stance == "reject"            # refute -> reject
    assert p.human_factor_involvement == "none"   # false -> none
    assert p.answerability == "answerable"


def test_bool_answerability():
    txt = '{"answer_text":"x","answerability":true}'
    p = parse_response(txt)
    assert p.answerability == "answerable"  # true -> answerable
