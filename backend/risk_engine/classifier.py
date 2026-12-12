
from .rules import RISK_SCORES


def classify_wind(wind_mph: float, load_weight: float) -> str:
    if wind_mph < 25:
        risk = "low"
    elif wind_mph < 35:
        risk = "moderate"
    elif wind_mph < 45:
        risk = "high"
    elif wind_mph < 55:
        risk = "severe"
    else:
        risk = "no_travel"

    if wind_mph >= 55:
        return "no_travel"

    if 45 <= wind_mph < 55 and load_weight > 30000:
        return "no_travel"

    if 35 <= wind_mph < 45 and load_weight > 40000:
        risk = "severe"

    return risk


def classify_rain(rain_in_per_hour: float) -> str:
    if rain_in_per_hour < 0:
        raise ValueError("Rain intensity cannot be negative.")

    if rain_in_per_hour < 0.10:
        return "low"
    elif rain_in_per_hour < 0.25:
        return "moderate"
    elif rain_in_per_hour < 0.50:
        return "high"
    elif rain_in_per_hour <= 1.00:
        return "severe"
    return "no_travel"


def classify_snow(snow_in_per_hour: float) -> str:
    if snow_in_per_hour < 0:
        raise ValueError("Snow intensity cannot be negative.")

    if snow_in_per_hour < 0.5:
        return "low"
    elif snow_in_per_hour < 1.0:
        return "moderate"
    elif snow_in_per_hour < 2.0:
        return "high"
    elif snow_in_per_hour <= 3.0:
        return "severe"
    return "no_travel"


def classify_checkpoint(
    wind_mph: float,
    rain_in_per_hour: float,
    snow_in_per_hour: float,
    load_weight: float,
) -> dict:
    classifications = {
        "wind": classify_wind(wind_mph, load_weight),
        "rain": classify_rain(rain_in_per_hour),
        "snow": classify_snow(snow_in_per_hour),
    }

    overall_risk = max(
        classifications.values(),
        key=lambda risk: RISK_SCORES[risk],
    )

    return {
        "conditions": classifications,
        "overall_risk": overall_risk,
        "is_no_travel": overall_risk == "no_travel",
    }
