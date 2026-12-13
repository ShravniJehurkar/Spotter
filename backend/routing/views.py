from datetime import datetime
from weather.services import WeatherAPIError
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from timezonefinder import TimezoneFinder
from .services import (
    geocode_location,
    get_alternative_routes,
    APIServiceError,
)
from .processor import process_routes

timezone_finder = TimezoneFinder(in_memory=True)


class RouteSearchView(APIView):

    def post(self, request):
        origin_name = request.data.get("origin")
        destination_name = request.data.get("destination")

        if not origin_name or not destination_name:
            return Response(
                {"error": "Origin and destination are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            origin = geocode_location(origin_name)
            destination = geocode_location(destination_name)
            origin_timezone = timezone_finder.timezone_at(
                lat=origin["latitude"],
                lng=origin["longitude"],
            )

            if not origin_timezone:
                raise ValueError("Could not determine the origin timezone.")

            origin["timezone"] = origin_timezone
            routes = get_alternative_routes(
                origin["latitude"],
                origin["longitude"],
                destination["latitude"],
                destination["longitude"],
            )

            return Response(
                {
                    "origin": origin,
                    "destination": destination,
                    "routes": routes,
                    "route_count": len(routes),
                }
            )

        except APIServiceError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )


class RouteAnalysisView(APIView):

    def post(self, request):
        origin_name = request.data.get("origin")
        destination_name = request.data.get("destination")
        departure_time = request.data.get("departure_time")
        load_weight = request.data.get("load_weight")
        interval_miles = request.data.get("interval_miles", 25)

        if not all([origin_name, destination_name, departure_time]):
            return Response(
                {"error": "Origin, destination and departure time are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            load_weight = float(load_weight)
            interval_miles = int(interval_miles)

            if load_weight <= 0:
                raise ValueError("Load weight must be positive.")

            if interval_miles not in (10, 25, 50):
                raise ValueError("Interval must be 10, 25 or 50 miles.")

            departure = datetime.fromisoformat(departure_time)

            origin = geocode_location(origin_name)
            destination = geocode_location(destination_name)
            origin_timezone = timezone_finder.timezone_at(
                lat=origin["latitude"],
                lng=origin["longitude"],
            )

            if not origin_timezone:
                raise ValueError("Could not determine the origin timezone.")

            origin["timezone"] = origin_timezone
            result = process_routes(
                origin=origin,
                destination=destination,
                departure_time=departure,
                load_weight=load_weight,
                interval_miles=interval_miles,
            )

            return Response(
                {
                    "origin": origin,
                    "destination": destination,
                    **result,
                }
            )

        except (ValueError, TypeError) as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except (APIServiceError, WeatherAPIError) as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
