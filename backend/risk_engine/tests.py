
from django.test import SimpleTestCase

from .classifier import (
    classify_wind,
    classify_rain,
    classify_snow,
    classify_checkpoint,
)
from .calculator import calculate_route_metrics
from .recommender import rank_routes


class WindClassificationTests(SimpleTestCase):

    def test_wind_thresholds(self):
        cases = [
            (24.9, 25000, "low"),
            (25, 25000, "moderate"),
            (35, 25000, "high"),
            (45, 25000, "severe"),
            (55, 25000, "no_travel"),
        ]

        for wind, load, expected in cases:
            with self.subTest(wind=wind):
                self.assertEqual(classify_wind(wind, load), expected)

    def test_heavy_load_restrictions(self):
        self.assertEqual(classify_wind(45, 30001), "no_travel")
        self.assertEqual(classify_wind(45, 30000), "severe")
        self.assertEqual(classify_wind(35, 40001), "severe")
        self.assertEqual(classify_wind(35, 40000), "high")

    def test_wind_55_is_no_travel_for_every_load(self):
        self.assertEqual(classify_wind(55, 10000), "no_travel")


class RainClassificationTests(SimpleTestCase):

    def test_rain_thresholds(self):
        cases = [
            (0.09, "low"),
            (0.10, "moderate"),
            (0.25, "high"),
            (0.50, "severe"),
            (1.00, "severe"),
            (1.01, "no_travel"),
        ]

        for rain, expected in cases:
            with self.subTest(rain=rain):
                self.assertEqual(classify_rain(rain), expected)

    def test_negative_rain_is_invalid(self):
        with self.assertRaises(ValueError):
            classify_rain(-0.1)


class SnowClassificationTests(SimpleTestCase):

    def test_snow_thresholds(self):
        cases = [
            (0.49, "low"),
            (0.5, "moderate"),
            (1.0, "high"),
            (2.0, "severe"),
            (3.0, "severe"),
            (3.1, "no_travel"),
        ]

        for snow, expected in cases:
            with self.subTest(snow=snow):
                self.assertEqual(classify_snow(snow), expected)

    def test_negative_snow_is_invalid(self):
        with self.assertRaises(ValueError):
            classify_snow(-0.1)


class CheckpointTests(SimpleTestCase):

    def test_highest_risk_determines_checkpoint(self):
        result = classify_checkpoint(
            wind_mph=20,
            rain_in_per_hour=0.3,
            snow_in_per_hour=0.2,
            load_weight=25000,
        )

        self.assertEqual(result["overall_risk"], "high")
        self.assertFalse(result["is_no_travel"])

    def test_no_travel_checkpoint(self):
        result = classify_checkpoint(
            wind_mph=55,
            rain_in_per_hour=0,
            snow_in_per_hour=0,
            load_weight=20000,
        )

        self.assertEqual(result["overall_risk"], "no_travel")
        self.assertTrue(result["is_no_travel"])



class RouteMetricsTests(SimpleTestCase):

    def test_route_metrics(self):
        checkpoints = [
            {"risk": {"overall_risk": "low"}, "segment_miles": 10},
            {"risk": {"overall_risk": "high"}, "segment_miles": 20},
            {"risk": {"overall_risk": "severe"}, "segment_miles": 15},
            {"risk": {"overall_risk": "no_travel"}, "segment_miles": 5},
        ]

        result = calculate_route_metrics(checkpoints)

        self.assertEqual(result["total_miles"], 50)
        self.assertEqual(result["high_miles"], 20)
        self.assertEqual(result["severe_miles"], 15)
        self.assertEqual(result["no_travel_miles"], 5)
        self.assertEqual(result["average_risk"], 2.1)
        self.assertFalse(result["is_safe"])

    def test_empty_checkpoints_are_rejected(self):
        with self.assertRaises(ValueError):
            calculate_route_metrics([])

    def test_zero_total_distance_is_rejected(self):
        checkpoints = [
            {"risk": {"overall_risk": "low"}, "segment_miles": 0}
        ]

        with self.assertRaises(ValueError):
            calculate_route_metrics(checkpoints)


class RouteRecommendationTests(SimpleTestCase):

    def test_routes_follow_lexicographical_priority(self):
        routes = [
            {
                "name": "Route A",
                "metrics": {
                    "severe_miles": 10,
                    "high_miles": 0,
                    "average_risk": 1,
                },
                "duration_minutes": 100,
            },
            {
                "name": "Route B",
                "metrics": {
                    "severe_miles": 0,
                    "high_miles": 20,
                    "average_risk": 2,
                },
                "duration_minutes": 150,
            },
            {
                "name": "Route C",
                "metrics": {
                    "severe_miles": 0,
                    "high_miles": 20,
                    "average_risk": 1,
                },
                "duration_minutes": 120,
            },
            {
                "name": "Route D",
                "metrics": {
                    "severe_miles": 0,
                    "high_miles": 20,
                    "average_risk": 1,
                },
                "duration_minutes": 90,
            },
        ]

        ranked = rank_routes(routes)

        self.assertEqual(
            [route["name"] for route in ranked],
            ["Route D", "Route C", "Route B", "Route A"],
        )

    def test_empty_routes_are_rejected(self):
        with self.assertRaises(ValueError):
            rank_routes([])
