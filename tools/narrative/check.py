"""Check a narrative draft against the facts it was written from.

  python tools/narrative/check.py FACTS.json DRAFT.json

Fails (exit 1, with reasons) if the draft uses a number that isn't in the facts, is too short or
too long, or uses phrasing the editorial guide rules out (docs/NARRATIVE.md).
"""
from __future__ import annotations

import json
import re
import sys

NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])")
TIME = re.compile(r"\b\d{1,2}:\d{2}\b")
BANNED = [
    r"\bbecause\b", r"\bdue to\b", r"\bthanks to\b", r"\bshould\b", r"\bmust\b", r"\bblame", r"\bgovernment",
    r"\bminister", r"\bpolicy\b", r"\bpoliticians?\b", r"\bworrying\b", r"\balarming\b", r"\bshocking\b",
    r"\bgreat news\b", r"\bdisappointing\b", r"\bfailure\b", r"\bscandal", r"!", r"\bwe\b", r"\bI\b",
    r"\bwill (?:be|see|rise|fall|continue)\b", r"\bexpected to\b", r"\blikely to\b", r"\ba tale of two\b",
    r"\bno surprise\b",
]
MIN_WORDS, MAX_WORDS = 120, 260


def strings(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, (str, int, float)) and not isinstance(x, bool):
        yield str(x)


def allowed_numbers(facts) -> tuple[set[str], set[str]]:
    nums, times = set(), set()
    for s in strings(facts):
        times.update(TIME.findall(s))
        dates = re.findall(r"\b(\d{4})-(\d{2})-(\d{2})", s)
        for y, _, d in dates:                    # an ISO date allows its year and day, not its month
            nums.update({y, str(int(d))})
        for n in NUM.findall(re.sub(r"\b\d{4}-\d{2}-\d{2}(?:T[\d:.+Z-]+)?", " ", s)):
            v = n.replace(",", "")
            nums.add(v)
            try:
                f = float(v)
                nums.add(str(round(f)))           # "12.4" in the facts allows "12"
                nums.add(f"{f:.1f}")
            except ValueError:
                pass
    return nums, times


def check(facts: dict, draft: dict) -> list[str]:
    problems = []
    paras = draft.get("paragraphs") or []
    if not 2 <= len(paras) <= 4:
        problems.append(f"needs 2 to 4 paragraphs, has {len(paras)}")
    text = "\n".join(paras)
    words = len(text.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"needs {MIN_WORDS} to {MAX_WORDS} words, has {words}")
    nums, times = allowed_numbers(facts)
    for t in TIME.findall(text):
        if t not in times:
            problems.append(f"time {t} isn't in the facts")
    for n in NUM.findall(TIME.sub(" ", text)):
        v = n.replace(",", "")
        if v not in nums:
            problems.append(f"number {n} isn't in the facts")
    for pat in BANNED:
        m = re.search(pat, text, flags=re.I if pat not in (r"\bI\b",) else 0)
        if m:
            problems.append(f"ruled-out phrasing: '{m.group(0)}'")
    return problems


def main() -> int:
    facts = json.load(open(sys.argv[1]))
    draft = json.load(open(sys.argv[2]))
    problems = check(facts, draft)
    if problems:
        print("FAIL")
        for p in problems:
            print(" -", p)
        return 1
    print(f"PASS: {len(' '.join(draft['paragraphs']).split())} words, every number found in the facts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
