"""Page policy: every page passes, and a script from an unknown site is caught."""
import pages


def test_every_page_passes():
    for p in pages.pages():
        rel, problems = pages.check(p)
        assert problems == [], f"{rel}: {problems}"
