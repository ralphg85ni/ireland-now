"""Narrative check: the published draft passes; a made-up number or a banned phrase fails."""
import copy
import json
from pathlib import Path

import check

ROOT = Path(__file__).resolve().parents[1]
FACTS = json.loads((ROOT / "data" / "weekly" / "2026-W51.json").read_text())
DRAFT = json.loads((ROOT / "data" / "weekly" / "2026-W51-narrative.json").read_text())


def test_published_draft_passes():
    assert check.check(FACTS, DRAFT) == []


def test_invented_number_fails():
    bad = copy.deepcopy(DRAFT)
    bad["paragraphs"][0] += " Some 4,321 people noticed."
    assert check.check(FACTS, bad)


def test_banned_phrase_fails():
    bad = copy.deepcopy(DRAFT)
    bad["paragraphs"][0] += " The government should act."
    assert check.check(FACTS, bad)
