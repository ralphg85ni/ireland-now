import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))
from area_cards import bikes as card  # noqa: E402
from areas import Ctx  # noqa: E402


class Fake(Ctx):
    def area_of(self, lat, lon, snap_km=8):
        return "dublin"


def test_card_only_where_there_is_a_scheme(tmp_path):
    (tmp_path / "bikes-now").mkdir()
    st = {"name": "GREEK STREET", "lat": 53.3, "lon": -6.2, "bikes": 0, "ebikes": 0, "spaces": 20}
    now = datetime.now(timezone.utc).isoformat()
    (tmp_path / "bikes-now" / "live.json").write_text(json.dumps(
        {"cities": {"dublin": {"updated_utc": now, "closed": False, "station_list": [st]}}}))
    out = card.build(Fake([{"id": "dublin"}, {"id": "cork"}, {"id": "mayo"}], {}, tmp_path, tmp_path))
    assert out["dublin"]["value"] == "1" and "Greek Street" in out["dublin"]["detail"][1]
    assert out["cork"]["note"] and out["mayo"] == {"skip": True}
