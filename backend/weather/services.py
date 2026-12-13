from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import requests
import time
import os
import threading
import logging
from timezonefinder import TimezoneFinder
from django.core.cache import cache
from risk_engine.classifier import classify_checkpoint
from email.utils import parsedate_to_datetime
from typing import Any

timezone_finder = TimezoneFinder(in_memory=True)

WEATHERAPI_URL = "https://api.weatherapi.com/v1/forecast.json"
WEATHERAPI_KEY = os.getenv("WEATHERAPI_KEY")

FORECAST_HOURS = 48
API_FORECAST_DAYS = 3
FORECAST_CACHE_SECONDS = 3600

BATCH_SIZE = 1
MAX_RETRIES = 2
WEATHER_REQUEST_LOCK = threading.Lock()

logger = logging.getLogger(__name__)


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


def _build_forecasts(data):
    """Convert WeatherAPI hourly data into Spotter forecast records."""

    try:
        forecast_days = data["forecast"]["forecastday"]
    except (KeyError, TypeError):
        raise WeatherAPIError("WeatherAPI returned invalid forecast data.")

    forecasts = []

    for day in forecast_days:
        for hour in day.get("hour", []):
            forecasts.append(
                {
                    "time": datetime.strptime(
                        hour["time"], "%Y-%m-%d %H:%M"
                    ).isoformat(),
                    "wind_mph": float(hour.get("wind_mph") or 0),
                    "rain_inches": float(hour.get("precip_in") or 0),
                    "snow_inches": float(hour.get("snow_cm") or 0) / 2.54,
                }
            )

    if not forecasts:
        raise WeatherAPIError("Weather forecast unavailable.")

    return forecasts


def _fetch_weather_forecast(latitude, longitude):
    """Fetch hourly WeatherAPI data and normalize timestamps to UTC."""

    if not WEATHERAPI_KEY:
        raise WeatherAPIError("WeatherAPI key is not configured.")

    try:
        response = requests.get(
            WEATHERAPI_URL,
            params={
                "key": WEATHERAPI_KEY,
                "q": f"{latitude},{longitude}",
                "days": API_FORECAST_DAYS,
                "aqi": "no",
                "alerts": "no",
            },
            timeout=(5, 20),
        )

        response.raise_for_status()
        data = response.json()

        if "error" in data:
            raise WeatherAPIError(
                f"WeatherAPI error: {data['error'].get('message', 'Unknown error')}"
            )

        forecasts = _build_forecasts(data)

        timezone_name = data["location"]["tz_id"]
        location_timezone = ZoneInfo(timezone_name)

        for forecast in forecasts:
            local_time = datetime.fromisoformat(forecast["time"])
            forecast["time"] = (
                local_time.replace(tzinfo=location_timezone)
                .astimezone(timezone.utc)
                .isoformat()
            )

        return forecasts

    except requests.RequestException as exc:
        logger.exception("WeatherAPI request failed.")
        raise WeatherAPIError(f"Weather request failed: {exc}") from exc
    except (KeyError, TypeError, ValueError) as exc:
        logger.exception("Invalid WeatherAPI response.")
        raise WeatherAPIError("WeatherAPI returned invalid forecast data.") from exc


def _weather_cache_key(latitude, longitude):
    return f"spotter_weather_5d_" f"{latitude:.4f}_{longitude:.4f}"


def _get_or_fetch_forecast(latitude, longitude):
    """Retrieve cached weather or fetch it from WeatherAPI."""

    key = _weather_cache_key(latitude, longitude)
    forecasts = cache.get(key)

    if forecasts is not None:
        return forecasts

    redis_lock = getattr(cache, "lock", None)
    lock: Any

    if callable(redis_lock):
        lock = redis_lock(
            "spotter_weatherapi_global_lock",
            timeout=240,
            blocking_timeout=30,
        )
    else:
        lock = WEATHER_REQUEST_LOCK

    acquired = False

    try:
        acquired = lock.acquire(blocking=True)

        if not acquired:
            raise WeatherAPIError(
                "Weather data is currently being fetched. " "Please try again shortly."
            )

        # Another request may have populated the cache.
        forecasts = cache.get(key)

        if forecasts is None:
            forecasts = _fetch_weather_forecast(
                latitude,
                longitude,
            )

            cache.set(
                key,
                forecasts,
                FORECAST_CACHE_SECONDS,
            )

        return forecasts

    finally:
        if acquired:
            lock.release()


def get_weather_forecast(latitude: float, longitude: float) -> dict:
    """Fetch and cache hourly weather for one location."""

    forecasts = _get_or_fetch_forecast(latitude, longitude)

    return {
        "latitude": latitude,
        "longitude": longitude,
        "forecasts": forecasts,
    }


def get_weather_for_checkpoints(checkpoints):
    """Fetch cached WeatherAPI forecasts for route checkpoints."""

    if not checkpoints:
        return []

    results = []

    for checkpoint in checkpoints:
        latitude = float(checkpoint["latitude"])
        longitude = float(checkpoint["longitude"])

        forecasts = _get_or_fetch_forecast(
            latitude,
            longitude,
        )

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
