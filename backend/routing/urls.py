from django.urls import path
from .views import RouteSearchView, RouteAnalysisView

urlpatterns = [
    path("search/", RouteSearchView.as_view(), name="route-search"),
    path("analyze/", RouteAnalysisView.as_view(), name="route-analysis"),
]