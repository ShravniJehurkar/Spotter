
import { useEffect, useState, type FormEvent } from "react";
import { Route as RouteIcon, Sun, Moon } from "lucide-react";

import { SpotterAnalytics } from "@/components/SpotterAnalytics";
import { MetricCardItem } from "@/components/watermelon/astrix-dashboard/components/astrix/dashboard-content";
import SpotterMap from "@/spotter/SpotterMap";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

import {
  analyzeRoutes,
  type RouteSearchRequest,
} from "@/features/routing/routing-api";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

import type { RouteAnalysisResponse } from "@/spotter/SpotterMap";

export default function SpotterDashboard() {
  const [analysis, setAnalysis] = useState<RouteAnalysisResponse | null>(null);

  const [origin, setOrigin] = useState("Chicago, Illinois");
  const [destination, setDestination] = useState("Indianapolis, Indiana");
  const [departureTime, setDepartureTime] = useState("");
  const [loadWeight, setLoadWeight] = useState("");
  const [intervalMiles, setIntervalMiles] = useState<10 | 25 | 50>(25);

  const [darkMode, setDarkMode] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);

    return () => {
      document.documentElement.classList.remove("dark");
    };
  }, [darkMode]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const weight = Number(loadWeight);

    if (!Number.isFinite(weight) || weight <= 0) {
      setError("Enter a valid positive load weight.");
      return;
    }

    if (!origin.trim() || !destination.trim()) {
      setError("Enter both origin and destination.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const request: RouteSearchRequest = {
        origin: origin.trim(),
        destination: destination.trim(),
        departure_time: departureTime,
        load_weight: weight,
        interval_miles: intervalMiles,
      };

      const result = await analyzeRoutes(request);

      setAnalysis(result as RouteAnalysisResponse);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Route analysis failed.",
      );
      setAnalysis(null);
    } finally {
      setLoading(false);
    }
  }

  const recommendedMetrics = analysis?.recommended_route.metrics;

  return (
    <main className="min-h-screen bg-background text-foreground">
      <header className="flex h-16 items-center justify-between border-b px-6">
        <div className="flex items-center gap-3">
          <div className="flex size-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <RouteIcon className="size-5" />
          </div>

          <div>
            <h1 className="text-lg font-semibold tracking-tight">
              Spotter
            </h1>
            <p className="text-xs text-muted-foreground">
              Weather-aware truck routing
            </p>
          </div>
        </div>

        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={() => setDarkMode((current) => !current)}
          aria-label="Toggle theme"
        >
          {darkMode ? (
            <Sun className="size-4" />
          ) : (
            <Moon className="size-4" />
          )}
        </Button>
      </header>

      <section className="grid items-start gap-5 p-5 lg:grid-cols-[350px_minmax(0,1fr)]">
        {/* LEFT SIDEBAR */}
        <aside className="space-y-5">
          <div>
            <p className="text-xs font-medium uppercase tracking-widest text-muted-foreground">
              Trip configuration
            </p>

            <h2 className="mt-2 text-2xl font-semibold">
              Plan your route
            </h2>

            <p className="mt-1 text-sm text-muted-foreground">
              Compare routes using weather conditions and truck load.
            </p>
          </div>

          <form
            onSubmit={handleSubmit}
            className="space-y-4 rounded-xl border bg-card p-4"
          >
            <label className="block space-y-2">
              <span className="text-sm font-medium">Origin</span>
              <Input
                value={origin}
                onChange={(event) => setOrigin(event.target.value)}
                placeholder="Enter starting location"
                required
              />
            </label>

            <label className="block space-y-2">
              <span className="text-sm font-medium">Destination</span>
              <Input
                value={destination}
                onChange={(event) => setDestination(event.target.value)}
                placeholder="Enter destination"
                required
              />
            </label>

            <label className="block space-y-2">
              <span className="text-sm font-medium">Departure time</span>
              <Input
                type="datetime-local"
                value={departureTime}
                onChange={(event) => setDepartureTime(event.target.value)}
                required
              />
            </label>

            <label className="block space-y-2">
              <span className="text-sm font-medium">Load weight (lb)</span>
              <Input
                type="number"
                min="1"
                value={loadWeight}
                onChange={(event) => setLoadWeight(event.target.value)}
                required
              />
            </label>

            <label className="block space-y-2">
              <span className="text-sm font-medium">
                Weather checkpoint interval
              </span>

              <select
                value={intervalMiles}
                onChange={(event) =>
                  setIntervalMiles(
                    Number(event.target.value) as 10 | 25 | 50,
                  )
                }
                className="h-10 w-full rounded-md border bg-background px-3 text-sm"
              >
                <option value={10}>Every 10 miles</option>
                <option value={25}>Every 25 miles</option>
                <option value={50}>Every 50 miles</option>
              </select>
            </label>

            <Button type="submit" disabled={loading} className="w-full">
              {loading ? "Analyzing routes..." : "Find safest routes"}
            </Button>

            {error && (
              <p role="alert" className="text-sm text-red-500">
                {error}
              </p>
            )}
          </form>

          {/* ASTRIX KPI CARDS */}
          <div className="grid grid-cols-2 gap-3">
            <MetricCardItem
              metric={{
                label: "Available routes",
                value: String(analysis?.route_count ?? "—"),
                footnote: "Alternative routes found",
              }}
            />

            <MetricCardItem
              metric={{
                label: "Average risk",
                value: recommendedMetrics
                  ? recommendedMetrics.average_risk.toFixed(2)
                  : "—",
                footnote: "Recommended route risk score",
              }}
            />

            <MetricCardItem
              metric={{
                label: "Severe miles",
                value: recommendedMetrics
                  ? recommendedMetrics.severe_miles.toFixed(1)
                  : "—",
                footnote: "Miles with severe weather",
              }}
            />

            <MetricCardItem
              metric={{
                label: "No-travel miles",
                value: recommendedMetrics
                  ? recommendedMetrics.no_travel_miles.toFixed(1)
                  : "—",
                footnote: "Unsafe travel distance",
              }}
            />
          </div>
        </aside>

        {/* RIGHT CONTENT */}
        <div className="min-w-0 space-y-5">
          {/* MAP */}
          <section className="relative h-[calc(100vh-170px)] min-h-[600px] min-w-0 overflow-hidden rounded-xl border bg-muted">
            <SpotterMap analysis={analysis} />
          </section>

          {/* ROUTE COMPARISON TABLE */}
          {analysis && (
            <section className="min-w-0 space-y-4 rounded-xl border bg-card p-4">
              <div>
                <p className="text-xs font-medium uppercase tracking-widest text-muted-foreground">
                  Route analytics
                </p>

                <h2 className="text-lg font-semibold">
                  Compare routes
                </h2>

                <p className="text-sm text-muted-foreground">
                  Weather risk and travel performance across all available
                  routes.
                </p>
              </div>

              <div className="overflow-x-auto rounded-xl border">
                <Table className="min-w-[1000px]">
                  <TableHeader>
                    <TableRow>
                      <TableHead>Route</TableHead>
                      <TableHead>Distance</TableHead>
                      <TableHead>Travel time</TableHead>
                      <TableHead>Moderate miles</TableHead>
                      <TableHead>High-risk miles</TableHead>
                      <TableHead>Severe miles</TableHead>
                      <TableHead>No-travel miles</TableHead>
                      <TableHead>Average risk</TableHead>
                      <TableHead>Status</TableHead>
                    </TableRow>
                  </TableHeader>

                  <TableBody>
                    {analysis.routes.map((route) => (
                      <TableRow key={route.route_id}>
                        <TableCell className="font-medium">
                          {route.name}
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {route.distance_miles.toFixed(1)} mi
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {Math.round(route.duration_minutes)} min
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {route.metrics.moderate_miles.toFixed(1)}
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {route.metrics.high_miles.toFixed(1)}
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {route.metrics.severe_miles.toFixed(1)}
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {route.metrics.no_travel_miles.toFixed(1)}
                        </TableCell>

                        <TableCell className="tabular-nums">
                          {route.metrics.average_risk.toFixed(2)}
                        </TableCell>

                        <TableCell>
                          {route.recommendation_rank === 1 ? (
                            <span className="inline-flex rounded-xl bg-success/10 px-3 py-1 text-xs font-medium text-success">
                              Recommended
                            </span>
                          ) : (
                            <span className="text-sm text-muted-foreground">
                              Alternative
                            </span>
                          )}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </section>
          )}

          {/* CAPITALIO ANALYTICS */}
          {analysis && (
            <SpotterAnalytics routes={analysis.routes} />
          )}
        </div>
      </section>
    </main>
  );
}
