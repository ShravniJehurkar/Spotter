from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import requests
import time
import threading
import logging
from timezonefinder import TimezoneFinder
from django.core.cache import cache
from risk_engine.classifier import classify_checkpoint
from email.utils import parsedate_to_datetime
from typing import Any

timezone_finder = TimezoneFinder(in_memory=True)

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
logger = logging.getLogger(__name__)
# Fetch sufficient provider data for checkpoint ETAs.
API_FORECAST_DAYS = 5

# The dashboard forecast timeline is strictly 0–48 hours from departure.
FORECAST_HOURS = 48

FORECAST_CACHE_SECONDS = 1800


BATCH_SIZE = 10
MAX_RETRIES = 3
WEATHER_REQUEST_LOCK = threading.Lock()


class WeatherAPIError(Exception):
    pass


def _get_retry_delay(response, attempt):
    """Calculate a safe retry delay using Retry-After when available."""
    retry_after = response.headers.get("Retry-After")

    if retry_after:
        try:
            return min(max(float(retry_after), 1), 120)
        except ValueError:
            try:
                retry_time = parsedate_to_datetime(retry_after)
                if retry_time.tzinfo is None:
                    retry_time = retry_time.replace(tzinfo=timezone.utc)

                delay = (retry_time - datetime.now(timezone.utc)).total_seconds()
                return min(max(delay, 1), 120)
            except (TypeError, ValueError, OverflowError):
                pass

    return 10 * (2**attempt)


def get_location_timezone(latitude, longitude):
    """Get the IANA timezone using geographic coordinates."""

    key = f"spotter_timezone_{latitude:.4f}_{longitude:.4f}"
    timezone_name = cache.get(key)

    if timezone_name is None:
        timezone_name = timezone_finder.timezone_at(
            lat=latitude,
            lng=longitude,
        )

        if not timezone_name:
            raise WeatherAPIError("Could not determine timezone for origin.")

        ZoneInfo(timezone_name)

        cache.set(
            key,
            timezone_name,
            FORECAST_CACHE_SECONDS,
        )

    return timezone_name


def convert_origin_local_to_utc(departure_time, origin):
    """Convert origin-local departure time to UTC."""

    if departure_time.tzinfo is not None:
        return departure_time.astimezone(timezone.utc)

    timezone_name = get_location_timezone(
        origin["latitude"],
        origin["longitude"],
    )

    origin_timezone = ZoneInfo(timezone_name)

    return departure_time.replace(tzinfo=origin_timezone).astimezone(timezone.utc)


def _build_forecasts(hourly):
    """Convert Open-Meteo hourly data into Spotter forecast records."""

    if not hourly or not hourly.get("time"):
        raise WeatherAPIError("Weather forecast unavailable.")

    required_fields = (
        "wind_speed_10m",
        "rain",
        "snowfall",
    )

    for field in required_fields:
        if field not in hourly:
            raise WeatherAPIError(f"Weather response is missing {field}.")

        if len(hourly[field]) != len(hourly["time"]):
            raise WeatherAPIError(f"Incomplete hourly weather data for {field}.")

    return [
        {
            "time": timestamp,
            "wind_mph": hourly["wind_speed_10m"][index],
            "rain_inches": hourly["rain"][index],
            "snow_inches": hourly["snowfall"][index],
        }
        for index, timestamp in enumerate(hourly["time"])
    ]


def _weather_cache_key(latitude, longitude):
    return f"spotter_weather_5d_" f"{latitude:.4f}_{longitude:.4f}"



def get_weather_forecast(latitude: float, longitude: float) -> dict:
    """Fetch and cache hourly weather using the shared Redis lock."""

    key = _weather_cache_key(latitude, longitude)
    forecasts = cache.get(key)

    if forecasts is None:
        redis_lock: Any = getattr(cache, "lock", None)
        lock: Any
        if callable(redis_lock):
            lock = redis_lock(
                "spotter_open_meteo_global_lock",
                timeout=240,
                blocking_timeout=5,
            )
        else:
            lock = WEATHER_REQUEST_LOCK

        acquired = False

        try:
            acquired = lock.acquire(blocking=True)

            if not acquired:
                raise WeatherAPIError(
                    "Weather data is currently being fetched. "
                    "Please try again shortly."
                )

            # Recheck after acquiring the shared lock.
            forecasts = cache.get(key)

            if forecasts is None:
                try:
                    response = requests.get(
                        OPEN_METEO_URL,
                        params={
                            "latitude": latitude,
                            "longitude": longitude,
                            "hourly": "wind_speed_10m,rain,snowfall",
                            "wind_speed_unit": "mph",
                            "precipitation_unit": "inch",
                            "timeformat": "iso8601",
                            "timezone": "UTC",
                            "forecast_days": API_FORECAST_DAYS,
                        },
                        timeout=(5, 15),
                    )

                    if response.status_code == 429:
                        logger.error(
                            "Open-Meteo 429 in get_weather_forecast. "
                            "Retry-After=%s, Response=%s",
                            response.headers.get("Retry-After"),
                            response.text[:500],
                        )
                        raise WeatherAPIError(
                            "Weather service is temporarily rate-limited. "
                            "Please try again shortly."
                        )

                    response.raise_for_status()
                    data = response.json()

                except requests.RequestException as exc:
                    raise WeatherAPIError(
                        f"Weather request failed: {exc}"
                    ) from exc

                forecasts = _build_forecasts(data.get("hourly"))

                cache.set(
                    key,
                    forecasts,
                    FORECAST_CACHE_SECONDS,
                )

        finally:
            if acquired:
                lock.release()

    return {
        "latitude": latitude,
        "longitude": longitude,
        "forecasts": forecasts,
    }


def get_weather_for_checkpoints(checkpoints):
    """Fetch checkpoint weather using shared Redis caching and retries."""

    if not checkpoints:
        return []

    checkpoint_keys = []
    missing_locations = {}

    for checkpoint in checkpoints:
        latitude = float(checkpoint["latitude"])
        longitude = float(checkpoint["longitude"])

        key = _weather_cache_key(latitude, longitude)
        checkpoint_keys.append(key)

        if cache.get(key) is None:
            missing_locations.setdefault(
                key,
                (latitude, longitude),
            )

    locations = list(missing_locations.items())

    for start in range(0, len(locations), BATCH_SIZE):
        batch = locations[start : start + BATCH_SIZE]

        # A shared Redis lock prevents multiple Gunicorn workers
        # from fetching the same batch simultaneously.
        lock_key = "spotter_open_meteo_global_lock"
        redis_lock: Any = getattr(cache, "lock", None)
        lock: Any

        if callable(redis_lock):
            lock = redis_lock(
                lock_key,
                timeout=240,
                blocking_timeout=5,
            )
        else:
            lock = WEATHER_REQUEST_LOCK

        acquired = False

        try:
            if redis_lock:
                acquired = lock.acquire(blocking=True)
                if not acquired:
                    raise WeatherAPIError(
                        "Weather data is currently being fetched. "
                        "Please try again shortly."
                    )
            else:
                lock.acquire()
                acquired = True

            # Another worker may have populated the cache while
            # this request was waiting for the lock.
            batch = [
                (key, coordinates)
                for key, coordinates in batch
                if cache.get(key) is None
            ]

            if not batch:
                continue

            latitudes = ",".join(str(item[1][0]) for item in batch)
            longitudes = ",".join(str(item[1][1]) for item in batch)

            params = {
                "latitude": latitudes,
                "longitude": longitudes,
                "hourly": "wind_speed_10m,rain,snowfall",
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timeformat": "iso8601",
                "timezone": "UTC",
                "forecast_days": API_FORECAST_DAYS,
            }

            data = None

            for attempt in range(MAX_RETRIES):
                try:
                    response = requests.get(
                        OPEN_METEO_URL,
                        params=params,
                        timeout=(5, 15),
                    )

                    # Do not keep a Gunicorn worker sleeping
                    # when the weather provider rate-limits us.
                    if response.status_code == 429:
                        logger.error(
                            "Open-Meteo 429 in get_weather_for_checkpoint "
                            "Retry-After=%s, Response=%s",
                            response.headers.get("Retry-After"),
                            response.text[:500],
                        )
                        raise WeatherAPIError(
                            "Weather service is temporarily rate-limited. "
                            "Please try again shortly."
                        )

                    if response.status_code in (500, 502, 503, 504):
                        if attempt == MAX_RETRIES - 1:
                            response.raise_for_status()

                        time.sleep(1 * (2**attempt))
                        continue

                    response.raise_for_status()
                    data = response.json()
                    break

                except requests.RequestException as exc:
                    if attempt == MAX_RETRIES - 1:
                        raise WeatherAPIError(
                            f"Weather request failed after "
                            f"{MAX_RETRIES} attempts: {exc}"
                        ) from exc

                    time.sleep(1 * (2**attempt))

            if isinstance(data, dict):
                data = [data]

            if not isinstance(data, list) or len(data) != len(batch):
                raise WeatherAPIError(
                    "Weather API returned an unexpected number of locations."
                )

            for (key, _), location_data in zip(batch, data):
                forecasts = _build_forecasts(location_data.get("hourly"))

                cache.set(
                    key,
                    forecasts,
                    FORECAST_CACHE_SECONDS,
                )

        finally:
            if acquired:
                lock.release()

    results = []

    for checkpoint, key in zip(checkpoints, checkpoint_keys):
        forecasts = cache.get(key)

        if forecasts is None:
            raise WeatherAPIError("Cached weather forecast could not be retrieved.")

        results.append(
            {
                "checkpoint_id": checkpoint["checkpoint_id"],
                "latitude": checkpoint["latitude"],
                "longitude": checkpoint["longitude"],
                "forecasts": forecasts,
            }
        )

    return results


def get_weather_at_time(forecast, arrival_time):
    """Find the forecast hour closest to the estimated arrival."""

    target = arrival_time

    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    else:
        target = target.astimezone(timezone.utc)

    available = []

    for item in forecast["forecasts"]:
        forecast_time = datetime.fromisoformat(item["time"].replace("Z", "+00:00"))

        if forecast_time.tzinfo is None:
            forecast_time = forecast_time.replace(tzinfo=timezone.utc)

        difference = abs((forecast_time - target).total_seconds())

        available.append((difference, item))

    if not available:
        raise WeatherAPIError("No forecast data available.")

    difference, closest = min(
        available,
        key=lambda item: item[0],
    )

    if difference > 3600:
        raise WeatherAPIError("No forecast available within one hour of arrival time.")

    return closest


def attach_weather_to_checkpoints(checkpoints, departure_time):
    """Attach ETA weather and departure-relative 48-hour forecasts."""
    checkpoint_forecasts = get_weather_for_checkpoints(checkpoints)

    if departure_time.tzinfo is None:
        raise WeatherAPIError("Departure time must be timezone-aware.")

    departure_utc = departure_time.astimezone(timezone.utc)

    forecast_end = departure_utc + timedelta(hours=FORECAST_HOURS)

    for checkpoint, forecast in zip(
        checkpoints,
        checkpoint_forecasts,
    ):
        hourly_forecasts = []

        for hour in forecast["forecasts"]:
            forecast_time = datetime.fromisoformat(hour["time"].replace("Z", "+00:00"))

            if forecast_time.tzinfo is None:
                forecast_time = forecast_time.replace(tzinfo=timezone.utc)

            if departure_utc <= forecast_time <= forecast_end:
                hourly_forecasts.append(hour)
        arrival_time = datetime.fromisoformat(checkpoint["estimated_arrival_time"])

        weather = get_weather_at_time(
            {"forecasts": forecast["forecasts"]},
            arrival_time,
        )

        checkpoint["weather"] = {
            "wind_mph": weather["wind_mph"],
            "rain_inches": weather["rain_inches"],
            "snow_inches": weather["snow_inches"],
            "forecast_time": weather["time"],
        }

        checkpoint["hourly_forecast"] = hourly_forecasts

    return checkpoints


def attach_risk_to_checkpoints(checkpoints, load_weight):
    """Attach risk classifications to ETA weather and hourly forecasts."""

    for checkpoint in checkpoints:
        weather = checkpoint["weather"]

        checkpoint["risk"] = classify_checkpoint(
            wind_mph=weather["wind_mph"],
            rain_in_per_hour=weather["rain_inches"],
            snow_in_per_hour=weather["snow_inches"],
            load_weight=load_weight,
        )

        checkpoint["hourly_forecast"] = [
            {
                **hour,
                "risk": classify_checkpoint(
                    wind_mph=hour["wind_mph"],
                    rain_in_per_hour=hour["rain_inches"],
                    snow_in_per_hour=hour["snow_inches"],
                    load_weight=load_weight,
                ),
            }
            for hour in checkpoint["hourly_forecast"]
        ]

    return checkpoints
