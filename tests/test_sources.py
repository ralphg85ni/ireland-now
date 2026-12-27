"""Every outside source is referenced, and the monthly data rows flag what's overdue."""
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipelines"))
import datasets  # noqa: E402
import sources   # noqa: E402

OURS = {"irelandnow.org", "www.irelandnow.org", "api.irelandnow.org", "github.com", "api.github.com"}
CODE = ["pipelines", "workers", "tools", "assets", "tiles", "area"]


def hosts_in_code():
    found = {}
    for folder in CODE:
        for path in (ROOT / folder).rglob("*"):
            if path.suffix in (".py", ".js") and "vendor" not in path.parts and path.name != "sources.py":
                for host in re.findall(r"https?://([a-z0-9][a-z0-9.-]*\.[a-z]{2,})", path.read_text(encoding="utf-8")):
                    found.setdefault(host, path.relative_to(ROOT))
    return found


def test_every_host_the_code_uses_is_referenced():
    listed = {h for _, rows in sources.SOURCES for s in rows for h in s["hosts"]}
    missing = {h: str(p) for h, p in hosts_in_code().items() if h not in listed | OURS}
    assert not missing, f"add these to pipelines/sources.py: {missing}"


def test_every_source_has_provider_link_and_licence():
    for group in sources.as_list():
        for s in group["sources"]:
            assert all(s[k] for k in ("data", "provider", "url", "licence", "pages")), s


def test_all_datasets_readable():
    rows = datasets.rows(ROOT / "data", date.today())
    assert [r["name"] for r in rows if r.get("note")] == []


def test_constraints_flagged_when_the_monthly_fetch_is_missed():
    checked = date.fromisoformat(datasets.constraints(ROOT / "data", date.today())["checked"])
    late = date.fromordinal(checked.toordinal() + 36)
    assert datasets.constraints(ROOT / "data", late)["overdue"]
    assert not datasets.constraints(ROOT / "data", checked)["overdue"]
