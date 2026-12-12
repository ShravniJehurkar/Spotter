
def rank_routes(routes: list[dict]) -> list[dict]:
    """
    Rank routes by:
    1. Fewest severe miles
    2. Fewest high-risk miles
    3. Lowest average risk
    4. Shortest travel time
    """

    if not routes:
        raise ValueError("At least one route is required.")

    return sorted(
        routes,
        key=lambda route: (
            route["metrics"]["severe_miles"],
            route["metrics"]["high_miles"],
            route["metrics"]["average_risk"],
            route["duration_minutes"],
        ),
    )
