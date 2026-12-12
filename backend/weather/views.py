
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .services import get_weather_forecast, WeatherAPIError


class WeatherForecastView(APIView):

    def get(self, request):
        latitude = request.query_params.get("latitude")
        longitude = request.query_params.get("longitude")

        if latitude is None or longitude is None:
            return Response(
                {"error": "Latitude and longitude are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            latitude = float(latitude)
            longitude = float(longitude)

            if not (-90 <= latitude <= 90):
                raise ValueError("Latitude must be between -90 and 90.")

            if not (-180 <= longitude <= 180):
                raise ValueError("Longitude must be between -180 and 180.")

            forecast = get_weather_forecast(latitude, longitude)

            return Response(forecast)

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except WeatherAPIError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )
