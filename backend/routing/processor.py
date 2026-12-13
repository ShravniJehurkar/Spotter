
from datetime import datetime

from .checkpoint import generate_checkpoints, add_checkpoint_etas
from .services import get_alternative_routes
from weather.services import (
    attach_weather_to_checkpoints,
    attach_risk_to_checkpoints,
    convert_origin_local_to_utc,
)
from risk_engine.calculator import calculate_route_metrics
from risk_engine.recommender import rank_routes


def process_routes(
    origin: dict,
    destination: dict,
    departure_time: datetime,
    load_weight: float,
    interval_miles: int = 25,
) -> dict:
    """
    Process alternative routes using shared weather retrieval.
    """

    departure_time = convert_origin_local_to_utc(
        departure_time,
        origin,
    )
    
    routes = get_alternative_routes(
        origin["latitude"],
        origin["longitude"],
        destination["latitude"],
        destination["longitude"],
    )

    if not routes:
        raise ValueError("No routes available for analysis.")

    checkpoint_groups = []
    all_checkpoints = []

    # Step 1: Generate checkpoints for every route.
    for route in routes:
        checkpoint_data = generate_checkpoints(
            route["geometry"],
            interval_miles,
            route["distance_miles"],
        )

        checkpoint_data = add_checkpoint_etas(
            checkpoint_data,
            departure_time,
            route["duration_minutes"],
        )

        checkpoints = checkpoint_data["checkpoints"]

        checkpoint_groups.append(checkpoints)
        all_checkpoints.extend(checkpoints)

    # Step 2: Fetch weather once for all route checkpoints.
    all_checkpoints = attach_weather_to_checkpoints(
        all_checkpoints,
        departure_time,
    )

    # Step 3: Calculate risk for all checkpoints.
    all_checkpoints = attach_risk_to_checkpoints(
        all_checkpoints,
        load_weight,
    )

    # Step 4: Distribute processed checkpoints back to routes.
    processed_routes = []
    offset = 0

    for route, original_checkpoints in zip(routes, checkpoint_groups):
        checkpoint_count = len(original_checkpoints)

        checkpoints = all_checkpoints[
            offset:offset + checkpoint_count
        ]

        offset += checkpoint_count

        metrics_input = [
            {
                "risk": checkpoint["risk"],
                "segment_miles": checkpoint["segment_miles"],
            }
            for checkpoint in checkpoints
        ]

        metrics = calculate_route_metrics(metrics_input)

        processed_routes.append(
            {
                **route,
                "metrics": metrics,
                "checkpoints": checkpoints,
            }
        )

    # Step 5: Rank routes.
    ranked_routes = rank_routes(processed_routes)

    for index, route in enumerate(ranked_routes):
        route["recommendation_rank"] = index + 1

    return {
        "routes": ranked_routes,
        "recommended_route": ranked_routes[0],
        "route_count": len(ranked_routes),
    }
