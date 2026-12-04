import pytest
from scorer import score_records


def test_guidance_scale_changes_output():
    recs = [{"base_score": 1.0, "guidance_delta": 0.5}, {"base_score": 2.0, "guidance_delta": -0.4}]
    s0 = score_records(recs, guidance_scale=0.0, strict=True)
    s2 = score_records(recs, guidance_scale=2.0, strict=True)
    assert s0 == pytest.approx([1.0, 2.0])
    assert s2 == pytest.approx([2.0, 1.2])


def test_strict_raises_loudly_on_malformed_record():
    bad = [{"base_score": 1.0, "guidance_delta": "nan_str"}]
    with pytest.raises(ValueError):
        score_records(bad, guidance_scale=1.0, strict=True)


def test_non_strict_skips_malformed_with_explicit_error_handling():
    mixed = [{"base_score": 1.0, "guidance_delta": 0.25}, {"base_score": 1.0}]
    out = score_records(mixed, guidance_scale=2.0, strict=False)
    assert out == pytest.approx([1.5])
