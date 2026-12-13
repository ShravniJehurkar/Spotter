import time
import requests

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
VALHALLA_URL = "https://valhalla1.openstreetmap.de/route"

HEADERS = {
    "User-Agent": "Spotter-WeatherAwareRouting/1.0",
    "X-Client-Id": "spotter-weather-aware-routing",
}


class APIServiceError(Exception):
    pass


def geocode_location(location: str) -> dict:
    """Convert a place/address into latitude and longitude."""
    try:
        response = requests.get(
            NOMINATIM_URL,
            params={
                "q": location,
                "format": "jsonv2",
                "limit": 1,
            },
            headers=HEADERS,
            timeout=20,
        )
        response.raise_for_status()
        results = response.json()

    except requests.RequestException as exc:
        raise APIServiceError(f"Geocoding failed: {exc}") from exc

    if not results:
        raise APIServiceError(f"Location not found: {location}")

    return {
        "display_name": results[0]["display_name"],
        "latitude": float(results[0]["lat"]),
        "longitude": float(results[0]["lon"]),
    }


def get_alternative_routes(origin_lat, origin_lon, destination_lat, destination_lon):
    """Fetch up to three alternative truck routes from Valhalla."""

    payload = {
        "locations": [
            {"lat": origin_lat, "lon": origin_lon},
            {"lat": destination_lat, "lon": destination_lon},
        ],
        "costing": "truck",
        "units": "miles",
        "alternates": 2,
        "format": "osrm",
        "shape_format": "geojson",
        "directions_type": "none",
    }

    last_error = None
    data = None
    for attempt in range(3):
        try:
            response = requests.post(
                VALHALLA_URL,
                json=payload,
                headers={
                    **HEADERS,
                    "Content-Type": "application/json",
                },
                timeout=(15, 60),
            )
            response.raise_for_status()
            data = response.json()
            break

        except requests.RequestException as exc:
            last_error = exc

            if attempt < 2:
                time.sleep(2**attempt)
            else:
                raise APIServiceError(
                    f"Truck routing provider unavailable after 3 attempts: {last_error}"
                ) from last_error

        except ValueError as exc:
            raise APIServiceError(
                f"Invalid response from truck routing provider: {exc}"
            ) from exc
    if data is None:
        raise APIServiceError(f"Truck routing failed: {last_error}")
    if data.get("code") != "Ok":
        raise APIServiceError(data.get("error", data.get("message", "No routes found")))

    routes = []

    for index, route in enumerate(data.get("routes", [])[:3]):
        routes.append(
            {
                "route_id": f"route_{index + 1}",
                "name": f"Route {chr(65 + index)}",
                "distance_miles": round(route["distance"] / 1609.344, 2),
                "duration_minutes": round(route["duration"] / 60, 2),
                "geometry": route["geometry"],
            }
        )

    if not routes:
        raise APIServiceError("No routes available.")

    return routes
