from math import radians, sin, cos, asin, sqrt
from datetime import datetime, timedelta

EARTH_RADIUS_MILES = 3958.7613


def haversine_distance(point1, point2):
    """Calculate distance between two [longitude, latitude] points."""

    lon1, lat1 = point1
    lon2, lat2 = point2

    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])

    dlon = lon2 - lon1
    dlat = lat2 - lat1

    a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2

    return 2 * EARTH_RADIUS_MILES * asin(sqrt(a))


def interpolate_point(start, end, fraction):
    """Interpolate a coordinate between two route points."""

    lon = start[0] + (end[0] - start[0]) * fraction
    lat = start[1] + (end[1] - start[1]) * fraction

    return [lon, lat]


def generate_checkpoints(
    route_geometry,
    interval_miles=25,
    route_distance_miles=None,
):
    """Generate checkpoints at fixed mileage intervals along a route."""

    if interval_miles not in (10, 25, 50):
        raise ValueError("Interval must be 10, 25 or 50 miles.")

    coordinates = route_geometry.get("coordinates", [])

    if len(coordinates) < 2:
        raise ValueError("Route must contain at least two coordinates.")

    cumulative_distances = [0.0]

    for index in range(1, len(coordinates)):
        segment_distance = haversine_distance(
            coordinates[index - 1],
            coordinates[index],
        )
        cumulative_distances.append(cumulative_distances[-1] + segment_distance)

    geometry_distance = cumulative_distances[-1]

    if geometry_distance <= 0:
        raise ValueError("Route geometry distance must be positive.")

    total_distance = (
        float(route_distance_miles)
        if route_distance_miles is not None
        else geometry_distance
    )

    if total_distance <= 0:
        raise ValueError("Route distance must be positive.")

    checkpoints = []

    for distance in range(interval_miles, int(total_distance) + 1, interval_miles):

        geometry_target = (distance / total_distance) * geometry_distance

        segment_index = 0

        while (
            segment_index < len(cumulative_distances) - 2
            and cumulative_distances[segment_index + 1] < geometry_target
        ):
            segment_index += 1

        start_distance = cumulative_distances[segment_index]
        end_distance = cumulative_distances[segment_index + 1]

        segment_length = end_distance - start_distance

        if segment_length <= 0:
            continue

        fraction = (geometry_target - start_distance) / segment_length

        point = interpolate_point(
            coordinates[segment_index],
            coordinates[segment_index + 1],
            fraction,
        )

        checkpoints.append(
            {
                "checkpoint_id": len(checkpoints) + 1,
                "distance_from_start_miles": float(distance),
                "longitude": point[0],
                "latitude": point[1],
            }
        )

    if not checkpoints or checkpoints[-1]["distance_from_start_miles"] < total_distance:
        checkpoints.append(
            {
                "checkpoint_id": len(checkpoints) + 1,
                "distance_from_start_miles": round(total_distance, 2),
                "longitude": coordinates[-1][0],
                "latitude": coordinates[-1][1],
            }
        )

    previous_distance = 0.0

    for checkpoint in checkpoints:
        current_distance = checkpoint["distance_from_start_miles"]
        checkpoint["segment_miles"] = round(current_distance - previous_distance, 2)
        previous_distance = current_distance

    return {
        "total_distance_miles": round(total_distance, 2),
        "interval_miles": interval_miles,
        "checkpoints": checkpoints,
    }


def add_checkpoint_etas(checkpoint_data, departure_time, duration_minutes):
    """
    Estimate checkpoint arrival times using proportional route distance.
    """
    if not isinstance(departure_time, datetime):
        raise TypeError("departure_time must be a datetime object.")

    total_distance = checkpoint_data["total_distance_miles"]

    if total_distance <= 0 or duration_minutes < 0:
        raise ValueError("Route distance must be positive and duration non-negative.")

    for checkpoint in checkpoint_data["checkpoints"]:
        distance_ratio = checkpoint["distance_from_start_miles"] / total_distance

        elapsed_minutes = duration_minutes * distance_ratio

        arrival_time = departure_time + timedelta(minutes=elapsed_minutes)

        checkpoint["estimated_arrival_time"] = arrival_time.isoformat()

    return checkpoint_data
