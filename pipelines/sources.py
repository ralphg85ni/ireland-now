"""Every outside source the site uses, with who publishes it and on what terms.

The status page lists all of these (status.py copies them into status.json), and
tests/test_sources.py fails if the code starts fetching from a host that isn't here.
Add a new source here in the same change that starts using it.
"""

OGL = "Open Government Licence v3.0"
CCBY = "CC BY 4.0"
# The wording EirGrid's open data licence asks for, shown wherever its dashboard data appears.
EIRGRID_CREDIT = "Supported by EirGrid Group Data."


def src(data, provider, url, licence, pages, hosts=()):
    return {"data": data, "provider": provider, "url": url, "licence": licence, "pages": pages, "hosts": list(hosts)}


SOURCES = [
    ("Electricity", [
        src("Live wind, demand and carbon intensity", "EirGrid and SONI Smart Grid Dashboard",
            "https://www.smartgriddashboard.com/", f"EirGrid Group open data licence. {EIRGRID_CREDIT}",
            "Wasted wind, Carbon now, area pages, Storms, This week", ["www.smartgriddashboard.com"]),
        src("Constraint and curtailment (dispatch-down), monthly", "EirGrid and SONI, Dispatch Down Summary Report",
            "https://www.soni.ltd.uk/grid/system-and-renewable-data-reports", "Published report, credited to EirGrid and SONI",
            "Wasted wind", ["www.soni.ltd.uk", "cms.soni.ltd.uk"]),
    ]),
    ("Weather, warnings and rivers", [
        src("Weather warnings, live and past", "Met Éireann", "https://www.met.ie/warnings", f"Met Éireann open data licence ({CCBY})",
            "Warnings, area pages, Storms, Rivers", ["www.met.ie", "data.gov.ie"]),
        src("Weather warnings, Northern Ireland", "Met Office",
            "https://weather.metoffice.gov.uk/warnings-and-advice/uk-warnings",
            "Met Office Weather Warnings, © Crown copyright", "Warnings, area pages, Storms", ["weather.metoffice.gov.uk"]),
        src("Storm names and dates", "Met Office UK Storm Centre",
            "https://weather.metoffice.gov.uk/warnings-and-advice/uk-storm-centre/index", "Credited to the Met Office", "Storms"),
        src("Daily weather stations and climate normals", "Met Éireann", "https://www.met.ie/climate/available-data", CCBY,
            "Last month vs normal", ["clidata.met.ie"]),
        src("Station and Northern Ireland climate series", "Met Office",
            "https://www.metoffice.gov.uk/research/climate/maps-and-data", f"© Crown copyright, {OGL}",
            "Last month vs normal", ["www.metoffice.gov.uk"]),
        src("Rainfall observations and forecast", "Met Éireann", "https://www.met.ie/about-us/specialised-services/open-data",
            f"Met Éireann open data licence ({CCBY})", "Rivers", ["opendata2.met.ie", "openaccess.pf.api.met.ie"]),
        src("River levels and flows", "Office of Public Works (waterlevel.ie, Hydro-Data)", "https://waterlevel.ie", CCBY,
            "Rivers, area pages, Storms", ["waterlevel.ie"]),
    ]),
    ("Travel", [
        src("Live train positions and punctuality", "Irish Rail real-time API", "http://api.irishrail.ie/realtime/",
            "No open licence stated; provided \"as is\"", "Trains, area pages, Storms", ["api.irishrail.ie"]),
        src("NI Railways real-time feed (checked daily, not working)", "Translink, via OpenDataNI",
            "https://admin.opendatani.gov.uk/dataset/real-time-rail-stations-arrivals-and-departures", OGL,
            "Trains", ["apis.opendatani.gov.uk"]),
        src("Bus timetables and live delays", "National Transport Authority (GTFS, GTFS-Realtime)",
            "https://developer.nationaltransport.ie/", f"{CCBY}, provided \"as is\"", "Buses, area pages",
            ["api.nationaltransport.ie", "www.transportforireland.ie"]),
        src("EV charge points and availability", "Transport Infrastructure Ireland, Data Exchange Platform",
            "https://dxp.tii.ie/", CCBY, "EV chargers, area pages", ["dxp.tii.ie"]),
        src("Bike share stations, Dublin", "dublinbikes (JCDecaux)", "https://data.gov.ie/dataset/dublinbikes-api",
            f"Open Licence (Licence Ouverte); {CCBY} on data.gov.ie", "Being logged; no page yet",
            ["api.cyclocity.fr", "developer.jcdecaux.com"]),
        src("Bike share stations, Belfast", "Beryl (Belfast Bikes)", "https://beryl.cc/",
            "CDLA Permissive 2.0", "Being logged; no page yet", ["beryl-gbfs-production.web.app", "beryl.cc"]),
    ]),
    ("Air", [
        src("Air quality, Ireland, and the index bands", "EPA Ireland via the European Environment Agency",
            "https://airindex.eea.europa.eu/", CCBY, "Air quality, area pages",
            ["air.discomap.eea.europa.eu", "airindex.eea.europa.eu", "eeadmz1-downloads-api-appservice.azurewebsites.net",
             "eeadmz1-downloads-webapp.azurewebsites.net"]),
        src("Air quality, Northern Ireland", "UK-AIR (Defra and DAERA)", "https://uk-air.defra.gov.uk/", OGL,
            "Air quality, area pages", ["uk-air.defra.gov.uk"]),
    ]),
    ("Schools, births and population", [
        src("School enrolments, Northern Ireland", "Department of Education (NI)",
            "https://www.education-ni.gov.uk/articles/school-enrolments-school-level-data", OGL,
            "Fewer children, area pages", ["www.education-ni.gov.uk"]),
        src("Primary school enrolments, Ireland", "Department of Education",
            "https://www.gov.ie/en/department-of-education/collections/primary-schools-enrolment-figures/",
            "Open data, free to reuse with attribution", "Fewer children, area pages", ["www.gov.ie", "assets.gov.ie"]),
        src("Births, pupil numbers and Census 2022 population", "Central Statistics Office", "https://data.cso.ie/", CCBY,
            "Fewer children, area pages", ["ws.cso.ie", "data.cso.ie"]),
        src("Births and population estimates", "NISRA", "https://www.nisra.gov.uk/", OGL,
            "Fewer children, area pages", ["www.nisra.gov.uk"]),
    ]),
    ("Maps", [
        src("County boundaries", "Tailte Éireann (OSi)", "https://data.gov.ie/", CCBY, "Area pages", ["utility.arcgis.com"]),
        src("Council boundaries", "OSNI, © Ordnance Survey of Northern Ireland", "https://www.opendatani.gov.uk/", OGL,
            "Area pages"),
        src("Map background", "© OpenStreetMap contributors", "https://www.openstreetmap.org/copyright",
            "Open Database Licence", "Trains, Air quality, EV chargers, Buses",
            ["tile.openstreetmap.org", "www.openstreetmap.org"]),
        src("Island outline", "Natural Earth", "https://www.naturalearthdata.com/", "Public domain", "Rivers"),
    ]),
]


def as_list():
    """For status.json: the same list without the host names, which are only for the test."""
    return [{"group": g, "sources": [{k: v for k, v in s.items() if k != "hosts"} for s in rows]} for g, rows in SOURCES]
