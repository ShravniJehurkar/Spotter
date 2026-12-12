from datetime import datetime, timezone
from unittest.mock import patch

from django.test import SimpleTestCase

from routing.processor import process_routes


class RouteProcessorTests(SimpleTestCase):

    def setUp(self):
        self.origin = {
            "latitude": 41.88,
            "longitude": -87.63,
        }

        self.destination = {
            "latitude": 39.77,
            "longitude": -86.15,
        }

        self.departure = datetime(
            2026, 12, 13, 8, 0, tzinfo=timezone.utc
        )

        self.route = {
            "route_id": "route_1",
            "name": "Route A",
            "distance_miles": 100.0,
            "duration_minutes": 120,
            "geometry": {
                "coordinates": [
                    [-87.63, 41.88],
                    [-87.0, 41.2],
                    [-86.15, 39.77],
                ]
            },
        }

    @patch("routing.processor.rank_routes")
    @patch("routing.processor.calculate_route_metrics")
    @patch("routing.processor.attach_risk_to_checkpoints")
    @patch("routing.processor.attach_weather_to_checkpoints")
    @patch("routing.processor.add_checkpoint_etas")
    @patch("routing.processor.generate_checkpoints")
    @patch("routing.processor.get_alternative_routes")
    @patch("routing.processor.convert_origin_local_to_utc")
    def test_process_routes_pipeline(
        self,
        mock_utc,
        mock_routes,
        mock_checkpoints,
        mock_etas,
        mock_weather,
        mock_risk,
        mock_metrics,
        mock_rank,
    ):
        mock_utc.return_value = self.departure
        mock_routes.return_value = [self.route]

        checkpoint_data = {
            "checkpoints": [
                {
                    "checkpoint_id": "checkpoint_1",
                    "segment_miles": 100.0,
                }
            ]
        }

        mock_checkpoints.return_value = checkpoint_data
        mock_etas.return_value = checkpoint_data

        weather_checkpoints = checkpoint_data["checkpoints"]
        mock_weather.return_value = weather_checkpoints

        risk_checkpoints = [
            {
                **weather_checkpoints[0],
                "risk": {
                    "overall_risk": "severe",
                    "is_no_travel": False,
                },
            }
        ]

        mock_risk.return_value = risk_checkpoints

        metrics = {
            "total_miles": 100.0,
            "severe_miles": 100.0,
            "high_miles": 0.0,
            "no_travel_miles": 0.0,
            "average_risk": 3.0,
            "is_safe": True,
        }

        mock_metrics.return_value = metrics
        mock_rank.side_effect = lambda routes: routes

        result = process_routes(
            self.origin,
            self.destination,
            self.departure,
            25000,
            25,
        )

        self.assertEqual(result["route_count"], 1)
        self.assertEqual(
            result["recommended_route"]["metrics"]["severe_miles"],
            100.0,
        )

        mock_weather.assert_called_once()
        mock_risk.assert_called_once()
        mock_metrics.assert_called_once()
        mock_rank.assert_called_once()