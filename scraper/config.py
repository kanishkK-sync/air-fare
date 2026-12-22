"""Aviation basket definition, carrier weights, and polite scraping constants."""

from pathlib import Path
from scraper.models import RouteSpec

SNAPSHOTS_DIR = Path(__file__).resolve().parent / "snapshots"

BOOKING_WINDOWS: dict[str, dict[str, float | int]] = {
    "T+1": {"offset_days": 1, "weight": 0.20},
    "T+7": {"offset_days": 7, "weight": 0.45},
    "T+30": {"offset_days": 30, "weight": 0.35},
}

CARRIERS: dict[str, dict[str, str | float]] = {
    "6E": {"name": "IndiGo", "weight": 0.58, "fare_factor": 0.98},
    "AI": {"name": "Air India", "weight": 0.24, "fare_factor": 1.12},
    "QP": {"name": "Akasa Air", "weight": 0.10, "fare_factor": 0.94},
    "SG": {"name": "SpiceJet", "weight": 0.08, "fare_factor": 0.96},
}

ROUTE_BASKET: list[RouteSpec] = [
    RouteSpec("DEL-BOM", "DEL", "New Delhi", "BOM", "Mumbai", "tier1", 0.22, 1148, 8450, 5600, 4350),
    RouteSpec("DEL-BLR", "DEL", "New Delhi", "BLR", "Bengaluru", "tier1", 0.15, 1740, 9800, 6450, 5100),
    RouteSpec("BOM-BLR", "BOM", "Mumbai", "BLR", "Bengaluru", "tier1", 0.13, 842, 7100, 4650, 3650),
    RouteSpec("DEL-HYD", "DEL", "New Delhi", "HYD", "Hyderabad", "tier1", 0.10, 1253, 8200, 5350, 4200),
    RouteSpec("MAA-DEL", "MAA", "Chennai", "DEL", "New Delhi", "tier1", 0.09, 1757, 9600, 6300, 4950),
    RouteSpec("CCU-DEL", "CCU", "Kolkata", "DEL", "New Delhi", "tier1", 0.09, 1305, 8500, 5550, 4400),
    RouteSpec("BLR-COK", "BLR", "Bengaluru", "COK", "Kochi", "tier2", 0.06, 365, 5200, 3450, 2750),
    RouteSpec("PNQ-DEL", "PNQ", "Pune", "DEL", "New Delhi", "tier2", 0.06, 1173, 8300, 5400, 4300),
    RouteSpec("HYD-VGA", "HYD", "Hyderabad", "VGA", "Vijayawada", "tier2", 0.05, 275, 4900, 3200, 2550),
    RouteSpec("AMD-BOM", "AMD", "Ahmedabad", "BOM", "Mumbai", "tier2", 0.05, 441, 4800, 3150, 2500),
]

USER_AGENTS: list[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15",
]
