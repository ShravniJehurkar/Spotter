import { useEffect, useRef, useState } from "react";
import {
  Map as MapLibreMap,
  NavigationControl,
  Popup,
  LngLatBounds,
  type GeoJSONSource,
} from "maplibre-gl";
import type { Feature, FeatureCollection, LineString, Point } from "geojson";
import "maplibre-gl/dist/maplibre-gl.css";

type RiskLevel = "low" | "moderate" | "high" | "severe" | "no_travel";
interface CheckpointRisk {
  conditions: {
    wind: RiskLevel;
    rain: RiskLevel;
    snow: RiskLevel;
  };
  overall_risk: RiskLevel;
  is_no_travel: boolean;
}

interface HourlyForecast {
  time: string;
  wind_mph: number;
  rain_inches: number;
  snow_inches: number;
  risk: CheckpointRisk;
}

interface Checkpoint {
  checkpoint_id: number;
  distance_from_start_miles: number;
  longitude: number;
  latitude: number;
  segment_miles: number;
  estimated_arrival_time: string;

  weather: {
    wind_mph: number;
    rain_inches: number;
    snow_inches: number;
    forecast_time: string;
  };

  risk: CheckpointRisk;

  hourly_forecast: HourlyForecast[];
}

interface Route {
  route_id: string;
  name: string;
  distance_miles: number;
  duration_minutes: number;
  geometry: {
    coordinates: [number, number][];
  };
  metrics: {
    total_miles: number;
    severe_miles: number;
    moderate_miles: number;
    high_miles: number;
    no_travel_miles: number;
    average_risk: number;
    is_safe: boolean;
  };
  checkpoints: Checkpoint[];
  recommendation_rank: number;
}

export interface RouteAnalysisResponse {
  origin: {
    display_name: string;
    latitude: number;
    longitude: number;
    timezone: string;
  };
  destination: {
    display_name: string;
    latitude: number;
    longitude: number;
  };
  routes: Route[];
  recommended_route: Route;
  route_count: number;
}

interface SpotterMapProps {
  analysis?: RouteAnalysisResponse | null;
}

const ROUTE_COLORS = ["#16a34a", "#2563eb", "#9333ea"];

const RISK_COLORS: Record<RiskLevel, string> = {
  low: "#16a34a",
  moderate: "#eab308",
  high: "#f97316",
  severe: "#dc2626",
  no_travel: "#7f1d1d",
};

function formatDuration(minutes: number) {
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = Math.round(minutes % 60);

  return `${hours}h ${remainingMinutes}m`;
}
function parseForecastTimestamp(timestamp: string): Date {
  const hasTimezone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(timestamp);

  return new Date(hasTimezone ? timestamp : `${timestamp}Z`);
}
function getForecastTimeline(analysis: RouteAnalysisResponse | null) {
  const checkpoint = analysis?.routes?.[0]?.checkpoints?.[0];

  return (checkpoint?.hourly_forecast ?? []).slice(0, 49);
}
const RISK_PRIORITY: Record<RiskLevel, number> = {
  low: 0,
  moderate: 1,
  high: 2,
  severe: 3,
  no_travel: 4,
};

function getCheckpointRiskAtHour(
  checkpoint: Checkpoint,
  hour: number,
): RiskLevel {
  return (
    checkpoint.hourly_forecast[hour]?.risk.overall_risk ??
    checkpoint.risk.overall_risk
  );
}

function findNearestCoordinateIndex(
  coordinates: [number, number][],
  checkpoint: Checkpoint,
): number {
  let nearestIndex = 0;
  let nearestDistance = Infinity;

  coordinates.forEach(([longitude, latitude], index) => {
    const distance =
      (longitude - checkpoint.longitude) ** 2 +
      (latitude - checkpoint.latitude) ** 2;

    if (distance < nearestDistance) {
      nearestDistance = distance;
      nearestIndex = index;
    }
  });

  return nearestIndex;
}

export default function SpotterMap({ analysis = null }: SpotterMapProps) {
  const mapContainer = useRef<HTMLDivElement | null>(null);
  const mapInstance = useRef<MapLibreMap | null>(null);
  const activePopup = useRef<Popup | null>(null);
  const activeCheckpointKey = useRef<string | null>(null);
  const [mapReady, setMapReady] = useState(false);
  const [selectedHour, setSelectedHour] = useState(0);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  type MapMode = "road" | "satellite" | "hybrid";

  const [mapMode, setMapMode] = useState<MapMode>("hybrid");
  const baseLayerIds = useRef<string[]>([]);
  const baseSymbolLayerIds = useRef<string[]>([]);
  //Initialize
  useEffect(() => {
    if (!mapContainer.current || mapInstance.current) return;

    const map = new MapLibreMap({
      container: mapContainer.current,

      style: "https://tiles.openfreemap.org/styles/positron",

      center: [0, 20],
      zoom: 2,
      minZoom: 1,
      maxZoom: 18,

      renderWorldCopies: true,
      fadeDuration: 0,
      maxTileCacheSize: 256,
    });

    map.addControl(new NavigationControl(), "top-right");

    map.on("error", (event) => {
      console.error("SPOTTER MAP ERROR:", event.error);
    });

    map.on("load", () => {
      console.log("SPOTTER MAP LOADED");

      const styleLayers = map.getStyle().layers ?? [];

      baseLayerIds.current = styleLayers.map((layer) => layer.id);

      baseSymbolLayerIds.current = styleLayers
        .filter((layer) => layer.type === "symbol")
        .map((layer) => layer.id);

      map.addSource("spotter-satellite", {
        type: "raster",
        tiles: [
          "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        ],
        tileSize: 256,
        attribution:
          "Imagery © Esri, Maxar, Earthstar Geographics, and the GIS User Community",
        maxzoom: 19,
      });

      const firstNonBackgroundLayer = styleLayers.find(
        (layer) => layer.type !== "background",
      );
      map.addLayer(
        {
          id: "spotter-satellite-layer",
          type: "raster",
          source: "spotter-satellite",
          layout: {
            visibility: "none",
          },
          paint: {
            "raster-opacity": 1,
            "raster-fade-duration": 0,
          },
        },
        firstNonBackgroundLayer?.id,
      );

      setMapReady(true);
      map.resize();
    });

    mapInstance.current = map;
    const resizeObserver = new ResizeObserver(() => {
      map.resize();
    });

    resizeObserver.observe(mapContainer.current);

    return () => {
      resizeObserver.disconnect();
      map.remove();
      mapInstance.current = null;
      setMapReady(false);
    };
  }, []);
  useEffect(() => {
    setSelectedHour(0);

    if (analysis?.recommended_route) {
      setSelectedRouteId(analysis.recommended_route.route_id);
    } else {
      setSelectedRouteId(null);
    }
  }, [analysis]);
  useEffect(() => {
    const map = mapInstance.current;

    if (!map || !mapReady) return;

    const satelliteVisible = mapMode !== "road";

    if (map.getLayer("spotter-satellite-layer")) {
      map.setLayoutProperty(
        "spotter-satellite-layer",
        "visibility",
        satelliteVisible ? "visible" : "none",
      );
    }

    baseLayerIds.current.forEach((layerId) => {
      if (!map.getLayer(layerId)) return;

      const isLabelLayer = baseSymbolLayerIds.current.includes(layerId);

      const visible =
        mapMode === "road" || (mapMode === "hybrid" && isLabelLayer);

      map.setLayoutProperty(
        layerId,
        "visibility",
        visible ? "visible" : "none",
      );
    });
  }, [mapReady, mapMode]);

  // Draw routes and checkpoints when API data becomes available.
  useEffect(() => {
    const map = mapInstance.current;

    if (!map || !mapReady || !analysis?.routes?.length) return;

    const routeFeatures: Feature<LineString>[] = analysis.routes.map(
      (route, index) => ({
        type: "Feature",
        properties: {
          route_id: route.route_id,
          route_name: route.name,
          color: ROUTE_COLORS[index % ROUTE_COLORS.length],
          recommended: route.route_id === analysis.recommended_route?.route_id,
        },
        geometry: {
          type: "LineString",
          coordinates: route.geometry.coordinates,
        },
      }),
    );

    const checkpointFeatures: Feature<Point>[] = analysis.routes.flatMap(
      (route) =>
        route.checkpoints.map((checkpoint) => ({
          type: "Feature",
          properties: {
            route_name: route.name,
            checkpoint_id: checkpoint.checkpoint_id,
            distance: checkpoint.distance_from_start_miles,
            arrival: checkpoint.estimated_arrival_time,
            forecast_time: checkpoint.weather.forecast_time,
            wind: checkpoint.weather.wind_mph,
            rain: checkpoint.weather.rain_inches,
            snow: checkpoint.weather.snow_inches,
            risk: checkpoint.risk.overall_risk,
            color: RISK_COLORS[checkpoint.risk.overall_risk],
          },
          geometry: {
            type: "Point",
            coordinates: [checkpoint.longitude, checkpoint.latitude],
          },
        })),
    );

    const routeData: FeatureCollection<LineString> = {
      type: "FeatureCollection",
      features: routeFeatures,
    };

    const checkpointData: FeatureCollection<Point> = {
      type: "FeatureCollection",
      features: checkpointFeatures,
    };

    // Create or update route source.
    const existingRoutes = map.getSource("spotter-routes") as
      | GeoJSONSource
      | undefined;

    if (existingRoutes) {
      existingRoutes.setData(routeData);
    } else {
      map.addSource("spotter-routes", {
        type: "geojson",
        data: routeData,
      });

      map.addLayer({
        id: "spotter-route-lines",
        type: "line",
        source: "spotter-routes",
        layout: {
          "line-join": "round",
          "line-cap": "round",
        },
        paint: {
          "line-color": ["get", "color"],
          "line-width": ["case", ["get", "recommended"], 7, 4],
          "line-opacity": ["case", ["get", "recommended"], 1, 0.65],
        },
      });
    }

    // Create or update checkpoint source.
    const existingCheckpoints = map.getSource("spotter-checkpoints") as
      | GeoJSONSource
      | undefined;

    if (existingCheckpoints) {
      existingCheckpoints.setData(checkpointData);
    } else {
      map.addSource("spotter-checkpoints", {
        type: "geojson",
        data: checkpointData,
      });

      // Weather risk heatmap.
      map.addLayer({
        id: "spotter-weather-heatmap",
        type: "circle",
        source: "spotter-checkpoints",
        paint: {
          "circle-radius": [
            "interpolate",
            ["linear"],
            ["zoom"],
            4,
            18,
            8,
            30,
            12,
            45,
          ],
          "circle-color": ["get", "color"],
          "circle-blur": 0.9,
          "circle-opacity": 0.38,
          "circle-stroke-width": 0,
        },
      });

      // Keep route lines above the heatmap.
      map.moveLayer("spotter-route-lines");

      // Checkpoint markers.
      map.addLayer({
        id: "spotter-checkpoint-circles",
        type: "circle",
        source: "spotter-checkpoints",
        paint: {
          "circle-radius": 6,
          "circle-color": ["get", "color"],
          "circle-stroke-width": 2,
          "circle-stroke-color": "#ffffff",
        },
      });
    }

    // Show checkpoint weather and risk on click.
    map.on("click", "spotter-checkpoint-circles", (event) => {
      const feature = event.features?.[0];

      if (!feature?.properties) return;

      const properties = feature.properties;
      activeCheckpointKey.current = `${properties.route_name}:${properties.checkpoint_id}`;

      activePopup.current?.remove();
      const coordinates = (feature.geometry as Point).coordinates as [
        number,
        number,
      ];

      activePopup.current = new Popup()
        .setLngLat(coordinates)
        .setHTML(
          `
              <div style="font-family: sans-serif; min-width: 210px; color: #111">
                <strong>${properties.route_name} · Checkpoint ${properties.checkpoint_id}</strong>

                <p>Distance: ${Number(properties.distance).toFixed(1)} miles</p>

                <p>Risk: <strong>${properties.risk}</strong></p>

                <p>Wind: ${properties.wind} mph</p>
                <p>Rain: ${properties.rain} in/hr</p>
                <p>Snow: ${properties.snow} in/hr</p>

                <hr style="margin: 8px 0; border-color: #ddd" />

                <p>
                  <strong>Estimated arrival:</strong>
                  ${parseForecastTimestamp(properties.arrival).toLocaleString(
                    "en-US",
                    {
                      timeZone: analysis.origin.timezone,
                      dateStyle: "medium",
                      timeStyle: "short",
                    },
                  )}
                </p>

                <p>
                  <strong>Weather forecast:</strong>
                  ${parseForecastTimestamp(
                    properties.forecast_time,
                  ).toLocaleString("en-US", {
                    timeZone: analysis.origin.timezone,
                    dateStyle: "medium",
                    timeStyle: "short",
                  })}
                </p>
              </div>
            `,
        )
        .addTo(map);
    });

    map.on("mouseenter", "spotter-checkpoint-circles", () => {
      map.getCanvas().style.cursor = "pointer";
    });

    map.on("mouseleave", "spotter-checkpoint-circles", () => {
      map.getCanvas().style.cursor = "";
    });

    // Fit the map to include every route.
    const bounds = new LngLatBounds();

    analysis.routes.forEach((route) => {
      route.geometry.coordinates.forEach((coordinate) => {
        bounds.extend(coordinate);
      });
    });

    map.fitBounds(bounds, {
      padding: 70,
      maxZoom: 10,
      duration: 1000,
    });
  }, [analysis, mapReady]);
  useEffect(() => {
    const map = mapInstance.current;

    if (!map || !mapReady || !analysis || !selectedRouteId) return;

    const selectedRoute = analysis.routes.find(
      (route) => route.route_id === selectedRouteId,
    );

    if (!selectedRoute) return;

    if (map.getLayer("spotter-route-lines")) {
      map.setPaintProperty("spotter-route-lines", "line-width", [
        "case",
        ["==", ["get", "route_id"], selectedRouteId],
        8,
        3,
      ]);

      map.setPaintProperty("spotter-route-lines", "line-opacity", [
        "case",
        ["==", ["get", "route_id"], selectedRouteId],
        1,
        0.2,
      ]);
    }

    const bounds = new LngLatBounds();

    selectedRoute.geometry.coordinates.forEach((coordinate) => {
      bounds.extend(coordinate);
    });

    map.fitBounds(bounds, {
      padding: 90,
      maxZoom: 10,
      duration: 800,
    });
  }, [analysis, mapReady, selectedRouteId]);
  useEffect(() => {
    const map = mapInstance.current;

    if (!map || !mapReady || !analysis) return;

    const source = map.getSource("spotter-checkpoints") as
      | GeoJSONSource
      | undefined;

    if (!source) return;

    const checkpointFeatures: Feature<Point>[] = analysis.routes.flatMap(
      (route) =>
        route.checkpoints.map((checkpoint) => {
          const forecast = checkpoint.hourly_forecast[selectedHour];
          const weather = forecast ?? checkpoint.weather;
          const risk = forecast?.risk ?? checkpoint.risk;

          return {
            type: "Feature",
            properties: {
              route_name: route.name,
              checkpoint_id: checkpoint.checkpoint_id,
              distance: checkpoint.distance_from_start_miles,
              arrival: checkpoint.estimated_arrival_time,
              forecast_time: forecast?.time ?? checkpoint.weather.forecast_time,
              wind: weather.wind_mph,
              rain: weather.rain_inches,
              snow: weather.snow_inches,
              risk: risk.overall_risk,
              color: RISK_COLORS[risk.overall_risk],
            },
            geometry: {
              type: "Point",
              coordinates: [checkpoint.longitude, checkpoint.latitude],
            },
          };
        }),
    );

    const checkpointData: FeatureCollection<Point> = {
      type: "FeatureCollection",
      features: checkpointFeatures,
    };

    source.setData(checkpointData);
    const popup = activePopup.current;
    const activeKey = activeCheckpointKey.current;

    if (popup?.isOpen() && activeKey) {
      const updatedFeature = checkpointFeatures.find(
        (item) =>
          `${item.properties?.route_name}:${item.properties?.checkpoint_id}` ===
          activeKey,
      );

      if (updatedFeature?.properties) {
        const p = updatedFeature.properties;

        popup.setHTML(`
      <div style="font-family:sans-serif; min-width:210px; color:#111">
        <strong>${p.route_name} · Checkpoint ${p.checkpoint_id}</strong>
        <p>Distance: ${Number(p.distance).toFixed(1)} miles</p>
        <p>Risk: <strong>${p.risk}</strong></p>
        <p>Wind: ${p.wind} mph</p>
        <p>Rain: ${p.rain} in/hr</p>
        <p>Snow: ${p.snow} in/hr</p>
        <hr style="margin:8px 0; border-color:#ddd" />
        <p><strong>Estimated arrival:</strong> ${parseForecastTimestamp(
          String(p.arrival),
        ).toLocaleString("en-US", {
          timeZone: analysis.origin.timezone,
          dateStyle: "medium",
          timeStyle: "short",
        })}</p>
        <p><strong>Weather forecast:</strong> ${parseForecastTimestamp(
          String(p.forecast_time),
        ).toLocaleString("en-US", {
          timeZone: analysis.origin.timezone,
          dateStyle: "medium",
          timeStyle: "short",
        })}</p>
      </div>
    `);
      }
    }
  }, [analysis, mapReady, selectedHour]);

  // Update the continuous weather-risk corridor.
  useEffect(() => {
    const map = mapInstance.current;

    if (!map || !mapReady || !analysis?.routes?.length) return;

    const corridorFeatures: Feature<LineString>[] = [];

    analysis.routes.forEach((route) => {
      const coordinates = route.geometry.coordinates;

      const checkpoints = [...route.checkpoints].sort(
        (a, b) => a.distance_from_start_miles - b.distance_from_start_miles,
      );

      for (let index = 0; index < checkpoints.length - 1; index++) {
        const first = checkpoints[index];
        const second = checkpoints[index + 1];

        const startIndex = findNearestCoordinateIndex(coordinates, first);

        const endIndex = findNearestCoordinateIndex(coordinates, second);

        if (endIndex <= startIndex) continue;

        const segmentCoordinates = coordinates.slice(startIndex, endIndex + 1);

        if (segmentCoordinates.length < 2) continue;

        const firstRisk = getCheckpointRiskAtHour(first, selectedHour);

        const secondRisk = getCheckpointRiskAtHour(second, selectedHour);

        // Use the higher risk of the two bounding checkpoints.
        const segmentRisk =
          RISK_PRIORITY[firstRisk] >= RISK_PRIORITY[secondRisk]
            ? firstRisk
            : secondRisk;

        corridorFeatures.push({
          type: "Feature",
          properties: {
            route_id: route.route_id,
            route_name: route.name,
            risk: segmentRisk,
            color: RISK_COLORS[segmentRisk],
          },
          geometry: {
            type: "LineString",
            coordinates: segmentCoordinates,
          },
        });
      }
    });

    const corridorData: FeatureCollection<LineString> = {
      type: "FeatureCollection",
      features: corridorFeatures,
    };

    const existingSource = map.getSource("spotter-risk-corridor") as
      | GeoJSONSource
      | undefined;

    if (existingSource) {
      existingSource.setData(corridorData);
    } else {
      map.addSource("spotter-risk-corridor", {
        type: "geojson",
        data: corridorData,
      });

      map.addLayer(
        {
          id: "spotter-risk-corridor-layer",
          type: "line",
          source: "spotter-risk-corridor",
          layout: {
            "line-join": "round",
            "line-cap": "round",
          },
          paint: {
            "line-color": ["get", "color"],
            "line-width": [
              "interpolate",
              ["linear"],
              ["zoom"],
              4,
              8,
              8,
              14,
              12,
              20,
            ],
            "line-opacity": 0.45,
            "line-blur": 2,
          },
        },
        map.getLayer("spotter-route-lines") ? "spotter-route-lines" : undefined,
      );
    }
  }, [analysis, mapReady, selectedHour]);
  return (
    <div className="relative h-full min-h-0 w-full overflow-hidden rounded-xl">
      <div className="absolute right-14 top-3 z-20 flex overflow-hidden rounded-lg border bg-white shadow-md">
        {(["road", "satellite", "hybrid"] as const).map((mode) => (
          <button
            key={mode}
            type="button"
            onClick={() => setMapMode(mode)}
            className={`px-3 py-2 text-xs font-medium capitalize transition-colors ${
              mapMode === mode
                ? "bg-gray-900 text-white"
                : "bg-white text-gray-700 hover:bg-gray-100"
            }`}
          >
            {mode}
          </button>
        ))}
      </div>
      {analysis &&
        (() => {
          const timeline = getForecastTimeline(analysis);

          if (!timeline.length) return null;
          const totalHours = Math.min(48, timeline.length - 1);
          const safeHour = Math.min(selectedHour, totalHours);
          const selectedForecast = timeline[safeHour];

          return (
            <div className="absolute bottom-3 right-3 z-20 w-80 rounded-xl border bg-white/95 p-4 shadow-lg">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-sm font-semibold text-gray-900">
                  48-Hour Weather Forecast
                </span>

                <span className="text-xs font-medium text-blue-700">
                  +{safeHour}h
                </span>
              </div>

              <input
                type="range"
                min={0}
                max={totalHours}
                step={1}
                value={safeHour}
                onChange={(event) =>
                  setSelectedHour(Number(event.target.value))
                }
                className="w-full cursor-pointer accent-blue-600"
              />

              <div className="mt-2 flex justify-between text-xs text-gray-500">
                <span>0h · Departure</span>
                <span>+48h</span>
              </div>

              <p className="mt-3 text-xs text-gray-700">
                {parseForecastTimestamp(selectedForecast.time).toLocaleString(
                  "en-US",
                  {
                    timeZone: analysis.origin.timezone,
                    dateStyle: "medium",
                    timeStyle: "short",
                  },
                )}
              </p>

              <div className="mt-3 grid grid-cols-3 gap-2 text-xs text-gray-700">
                <div>
                  <p className="text-gray-500">Wind</p>
                  <p className="font-semibold">
                    {selectedForecast.wind_mph} mph
                  </p>
                </div>

                <div>
                  <p className="text-gray-500">Rain</p>
                  <p className="font-semibold">
                    {selectedForecast.rain_inches} in/hr
                  </p>
                </div>

                <div>
                  <p className="text-gray-500">Snow</p>
                  <p className="font-semibold">
                    {selectedForecast.snow_inches} in/hr
                  </p>
                </div>
              </div>
            </div>
          );
        })()}
      <div
        ref={mapContainer}
        className="absolute inset-0 h-full w-full"
        style={{ height: "100%", width: "100%" }}
      />

      {analysis && (
        <div className="absolute left-3 top-3 z-10 max-w-[260px] rounded-lg border bg-white/95 p-3 shadow-md">
          <p className="mb-2 text-sm font-semibold text-gray-900">
            Route overview
          </p>

          {analysis.routes.map((route, index) => (
            <button
              key={route.route_id}
              type="button"
              onClick={() => setSelectedRouteId(route.route_id)}
              className={`mb-2 w-full rounded-md p-2 text-left transition-colors ${
                selectedRouteId === route.route_id
                  ? "bg-gray-100"
                  : "hover:bg-gray-50"
              }`}
            >
              <div className="flex items-center gap-2 text-xs">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{
                    backgroundColor: ROUTE_COLORS[index % ROUTE_COLORS.length],
                  }}
                />
                <span className="font-medium text-gray-800">{route.name}</span>
                {route.recommendation_rank === 1 && (
                  <span className="text-green-700">Recommended</span>
                )}
              </div>

              <p className="ml-4 text-xs text-gray-500">
                {route.distance_miles.toFixed(1)} mi ·{" "}
                {formatDuration(route.duration_minutes)}
              </p>
            </button>
          ))}
        </div>
      )}

      <div className="absolute bottom-3 left-3 z-10 rounded-lg border bg-white/95 p-3 shadow-md">
        <p className="mb-2 text-xs font-semibold text-gray-800">
          Checkpoint weather risk
        </p>

        {(Object.entries(RISK_COLORS) as [RiskLevel, string][]).map(
          ([risk, color]) => (
            <div key={risk} className="mb-1 flex items-center gap-2 last:mb-0">
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: color }}
              />
              <span className="text-xs capitalize text-gray-700">
                {risk.replace("_", " ")}
              </span>
            </div>
          ),
        )}
      </div>
    </div>
  );
}
