
WEATHER_THRESHOLDS = {
    "wind": {
        "moderate": (25, 35),
        "high": (35, 45),
        "severe": (45, 55),
        "no_travel": (55, float("inf")),
    },
    "rain": {
        "moderate": (0.10, 0.25),
        "high": (0.25, 0.50),
        "severe": (0.50, 1.00),
        "no_travel": (1.00, float("inf")),
    },
    "snow": {
        "moderate": (0.5, 1.0),
        "high": (1.0, 2.0),
        "severe": (2.0, 3.0),
        "no_travel": (3.0, float("inf")),
    },
}

LOAD_RULES = {
    "wind_no_travel": 55,
    "heavy_load_no_travel": {
        "min_wind": 45,
        "min_load": 30000,
    },
    "heavy_load_severe": {
        "min_wind": 35,
        "min_load": 40000,
    },
}

RISK_SCORES = {
    "low": 0,
    "moderate": 1,
    "high": 2,
    "severe": 3,
    "no_travel": 4,
}
