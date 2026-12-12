
from .rules import RISK_SCORES


def calculate_route_metrics(checkpoints: list[dict]) -> dict:
    """
    Calculate route-level risk metrics using segment distances.
    """

    if not checkpoints:
        raise ValueError("Route must contain at least one checkpoint.")

    moderate_miles = 0.0
    severe_miles = 0.0
    high_miles = 0.0
    no_travel_miles = 0.0
    total_miles = 0.0
    weighted_risk_score = 0.0

    for checkpoint in checkpoints:
        risk = checkpoint["risk"]["overall_risk"]
        miles = float(checkpoint["segment_miles"])

        if risk not in RISK_SCORES:
            raise ValueError(f"Invalid risk classification: {risk}")

        if miles < 0:
            raise ValueError("Segment miles cannot be negative.")

        total_miles += miles
        weighted_risk_score += RISK_SCORES[risk] * miles
        if risk == "moderate":
            moderate_miles += miles
        elif risk == "high":
            high_miles += miles
        elif risk == "severe":
            severe_miles += miles
        elif risk == "no_travel":
            no_travel_miles += miles

    if total_miles <= 0:
        raise ValueError("Total route distance must be positive.")

    average_risk = weighted_risk_score / total_miles

    return {
        "total_miles": round(total_miles, 2),
        "severe_miles": round(severe_miles, 2),
        "moderate_miles": round(moderate_miles, 2),
        "high_miles": round(high_miles, 2),
        "no_travel_miles": round(no_travel_miles, 2),
        "average_risk": round(average_risk, 3),
        "is_safe": no_travel_miles == 0,
    }
