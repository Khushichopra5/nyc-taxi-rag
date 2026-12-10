from api.rag.confidence import confidence


def test_confidence_bounds():
    assert 0.05 <= confidence([], False, 0) <= 0.95
    assert 0.05 <= confidence([{"score": 0.99}], True, 3) <= 0.95
    assert confidence([{"score": 0.99}], True, 3) > confidence([], False, 0)


def test_confidence_handles_negative_scores():
    assert confidence([{"score": -1.0}], False, 0) == 0.05
