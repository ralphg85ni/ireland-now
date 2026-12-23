"""Last month vs normal: normals, records, name tidying and the daily-file reader."""
import climate_month as c


def series(values_by_year, month=11):
    return {(y, month): v for y, v in values_by_year.items()}


def test_compare_normal_and_since():
    s = series({y: 100.0 for y in range(1991, 2021)} | {1985: 200.0, 2026: 150.0})
    r = c.compare(s, 2026, 11, "rain")
    assert r["normal"] == 100.0 and r["pct"] == 150 and r["since"] == 1985 and r["direction"] == "above"


def test_record_and_too_few_years():
    s = series({y: 10.0 for y in range(1991, 2021)} | {2026: 12.0})
    assert c.compare(s, 2026, 11, "temp")["since"] is None          # a record
    short = series({y: 10.0 for y in range(2000, 2021)} | {2026: 12.0})
    assert c.compare(short, 2026, 11, "temp") is None               # under 24 years: no normal


def test_implausible_values_are_left_out():
    s = series({y: 8.0 for y in range(1991, 2021)} | {2026: 30.0})
    assert c.compare(s, 2026, 11, "temp") is None


def test_names():
    assert c.nice("BALLYSHANNON (Cathleen'S Fall)") == "Ballyshannon (Cathleen's Fall)"
    assert c.nice("ATHLONE O.P.W.") == "Athlone OPW"
    assert c.nice("ROSCOMMON (Voc.Sch.) II") == "Roscommon (Voc.Sch.) II"


def test_daily_reader_needs_complete_months():
    rows = ["date,ind,rain,ind,maxtp,ind,mintp"] + [f"{d:02d}-nov-2026,0,1.0,0,10,0,4" for d in range(1, 31)] \
        + [f"{d:02d}-dec-2026,0,1.0,0,9,0,3" for d in range(1, 11)]
    m = c.me_monthly("Station: test\n" + "\n".join(rows))
    assert m["rain"][(2026, 11)] == 30.0 and m["temp"][(2026, 11)] == 7.0
    assert (2026, 12) not in m["rain"]                               # only 10 of 31 days
