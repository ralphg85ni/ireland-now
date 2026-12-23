"""Accuracy check: the quote guard and the verdict thresholds; November 2026 stays all-match."""
import verify


def test_quote_must_contain_the_figure():
    assert verify.in_quote(111, "111% (140.5 mm) at Cork Airport")
    assert not verify.in_quote(112, "111% (140.5 mm) at Cork Airport")
    assert verify.in_quote(-0.7, "an anomaly of −0.7°C")


def test_verdicts():
    assert verify.verdict(111, 110, "%")[0] == "match"
    assert verify.verdict(111, 107, "%")[0] == "close"
    assert verify.verdict(111, 104, "%")[0] == "differs"
    assert verify.verdict(-1.0, -0.9, "°C")[0] == "match"
    assert verify.verdict(-1.0, -0.6, "°C")[0] == "differs"
    assert verify.verdict(140.5, 141.0, "mm")[0] == "match"
    assert verify.verdict(1, None, "%")[0] == "not compared"


def test_november_2026_still_matches(tmp_path, monkeypatch):
    # write the result to a temporary folder, not the published one
    (tmp_path / "claims").mkdir()
    (tmp_path / "claims" / "2026-11.json").write_text((verify.CHECKS / "claims" / "2026-11.json").read_text())
    monkeypatch.setattr(verify, "CHECKS", tmp_path)
    out = verify.check("2026-11")
    assert out["counts"]["match"] == len(out["rows"]) == 28
