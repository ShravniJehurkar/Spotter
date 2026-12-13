
from datetime import datetime, timezone
from unittest.mock import patch

from django.test import SimpleTestCase

from weather.services import (
    WeatherAPIError,
    _build_forecasts,
    get_weather_at_time,
    attach_weather_to_checkpoints,
    attach_risk_to_checkpoints,
)


class WeatherServiceTests(SimpleTestCase):

    def setUp(self):
        self.hourly_data = {
            "forecast": {
                "forecastday": [
                    {
                        "hour": [
                            {
                                "time": "2026-12-13 08:00",
                                "wind_mph": 20,
                                "precip_in": 0.0,
                                "snow_cm": 0.0,
                            },
                            {
                                "time": "2026-12-13 09:00",
                                "wind_mph": 30,
                                "precip_in": 0.15,
                                "snow_cm": 1.27,
                            },
                            {
                                "time": "2026-12-13 10:00",
                                "wind_mph": 40,
                                "precip_in": 0.30,
                                "snow_cm": 2.54,
                            },
                        ]
                    }
                ]
            }
        }

    def test_build_forecasts(self):
        forecasts = _build_forecasts(self.hourly_data)

        self.assertEqual(len(forecasts), 3)
        self.assertEqual(forecasts[0]["wind_mph"], 20)
        self.assertEqual(forecasts[1]["rain_inches"], 0.15)
        self.assertAlmostEqual(forecasts[2]["snow_inches"], 1.0)

    def test_build_forecasts_rejects_missing_data(self):
        with self.assertRaises(WeatherAPIError):
            _build_forecasts({})

    def test_get_weather_at_time(self):
        forecast = _build_forecasts(self.hourly_data)

        result = get_weather_at_time(
            {"forecasts": forecast},
            datetime.fromisoformat("2026-12-13T09:00"),
        )

        self.assertEqual(result["wind_mph"], 30)

    def test_get_weather_at_time_rejects_distant_forecast(self):
        forecast = _build_forecasts(self.hourly_data)

        with self.assertRaises(WeatherAPIError):
            get_weather_at_time(
                {"forecasts": forecast},
                datetime.fromisoformat("2026-12-14T12:00"),
            )

    @patch("weather.services.get_weather_for_checkpoints")
    def test_attach_weather_preserves_hourly_forecast(self, mock_weather):
        hourly = _build_forecasts(self.hourly_data)

        mock_weather.return_value = [
            {
                "checkpoint_id": "checkpoint_1",
                "latitude": 41.0,
                "longitude": -87.0,
                "forecasts": hourly,
            }
        ]

        checkpoints = [
            {
                "checkpoint_id": "checkpoint_1",
                "latitude": 41.0,
                "longitude": -87.0,
                "estimated_arrival_time": "2026-12-13T09:00",
            }
        ]

        result = attach_weather_to_checkpoints(
            checkpoints,
            datetime(2026, 12, 13, 8, 0, tzinfo=timezone.utc),
        )

        self.assertEqual(result[0]["weather"]["wind_mph"], 30)
        self.assertEqual(len(result[0]["hourly_forecast"]), 3)

    def test_attach_risk_to_hourly_forecasts(self):
        checkpoints = [
            {
                "checkpoint_id": "checkpoint_1",
                "weather": {
                    "wind_mph": 20,
                    "rain_inches": 0.0,
                    "snow_inches": 0.0,
                },
                "hourly_forecast": [
                    {
                        "time": "2026-12-13T08:00",
                        "wind_mph": 20,
                        "rain_inches": 0.0,
                        "snow_inches": 0.0,
                    },
                    {
                        "time": "2026-12-13T09:00",
                        "wind_mph": 40,
                        "rain_inches": 0.3,
                        "snow_inches": 1.0,
                    },
                ],
            }
        ]

        result = attach_risk_to_checkpoints(checkpoints, 25000)

        forecasts = result[0]["hourly_forecast"]

        self.assertEqual(forecasts[0]["risk"]["overall_risk"], "low")
        self.assertEqual(forecasts[1]["risk"]["overall_risk"], "high")
        self.assertFalse(forecasts[0]["risk"]["is_no_travel"])
        self.assertFalse(forecasts[1]["risk"]["is_no_travel"])

    def test_hourly_forecast_applies_heavy_load_restrictions(self):
        checkpoints = [
            {
                "checkpoint_id": "checkpoint_2",
                "weather": {
                    "wind_mph": 20,
                    "rain_inches": 0.0,
                    "snow_inches": 0.0,
                },
                "hourly_forecast": [
                    {
                        "time": "2026-12-13T10:00",
                        "wind_mph": 50,
                        "rain_inches": 0.0,
                        "snow_inches": 0.0,
                    }
                ],
            }
        ]

        result = attach_risk_to_checkpoints(checkpoints, 35000)

        risk = result[0]["hourly_forecast"][0]["risk"]

        self.assertEqual(risk["overall_risk"], "no_travel")
        self.assertTrue(risk["is_no_travel"])
