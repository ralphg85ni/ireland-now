"""/.well-known/security.txt must not be allowed to lapse."""
from datetime import datetime, timedelta, timezone
from pathlib import Path


def test_security_txt_has_a_contact_and_is_not_about_to_expire():
    lines = (Path(__file__).resolve().parents[1] / ".well-known/security.txt").read_text().splitlines()
    fields = dict(line.split(": ", 1) for line in lines if line)
    assert fields["Contact"].startswith("mailto:")
    expires = datetime.fromisoformat(fields["Expires"].replace("Z", "+00:00"))
    assert expires - datetime.now(timezone.utc) > timedelta(days=30), "renew the Expires date"
