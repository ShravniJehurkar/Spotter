import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  DashboardCard,
  DetailHeader,
  DetailTag,
  DashboardChartTooltip,
  ChartMarker,
} from "@/components/watermelon/capitalio-dashboard/components/capitalio/shared";

type RiskLevel = "low" | "moderate" | "high" | "severe" | "no_travel";

type SpotterRoute = {
  route_id: string;
  name: string;
  distance_miles: number;
  duration_minutes: number;
  recommendation_rank: number;
  metrics: {
    total_miles: number;
    moderate_miles: number;
    high_miles: number;
    severe_miles: number;
    no_travel_miles: number;
    average_risk: number;
    is_safe: boolean;
  };
  checkpoints: {
    checkpoint_id: number;
    distance_from_start_miles: number;
    hourly_forecast: {
      time: string;
      wind_mph: number;
      rain_inches: number;
      snow_inches: number;
      risk: {
        overall_risk: RiskLevel;
      };
    }[];
  }[];
};

type ChartRoute = {
  route_id: string;
  name: string;
  averageRisk: number;
  moderate: number;
  high: number;
  severe: number;
  noTravel: number;
  totalRiskMiles: number;
};

const riskScores: Record<RiskLevel, number> = {
  low: 0,
  moderate: 1,
  high: 2,
  severe: 3,
  no_travel: 4,
};

const demoRoutes: ChartRoute[] = [
  {
    route_id: "demo_a",
    name: "Route A",
    averageRisk: 0.8,
    moderate: 5,
    high: 10,
    severe: 0,
    noTravel: 0,
    totalRiskMiles: 15,
  },
  {
    route_id: "demo_b",
    name: "Route B",
    averageRisk: 1.6,
    moderate: 10,
    high: 25,
    severe: 15,
    noTravel: 0,
    totalRiskMiles: 50,
  },
  {
    route_id: "demo_c",
    name: "Route C",
    averageRisk: 2.4,
    moderate: 20,
    high: 20,
    severe: 30,
    noTravel: 10,
    totalRiskMiles: 80,
  },
];

const demoForecastData = Array.from({ length: 49 }, (_, hour) => {
  const getRisk = (levels: number[]) => {
    const stage = Math.min(Math.floor(hour / 10), 4);
    return levels[stage];
  };

  const baseTime = new Date("2026-12-13T08:00:00Z");
  const time = new Date(baseTime.getTime() + hour * 60 * 60 * 1000);

  return {
    time: time.toLocaleString([], {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }),
    demo_a: getRisk([0, 1, 2, 1, 0]),
    demo_b: getRisk([1, 2, 3, 2, 1]),
    demo_c: getRisk([2, 3, 4, 3, 2]),
  };
});

const legend = [
  { label: "Moderate miles", color: "#EAB308" },
  { label: "High-risk miles", color: "#FF7A00" },
  { label: "Severe miles", color: "#E10B05" },
  { label: "No-travel miles", color: "#7F1D1D" },
];

export function SpotterAnalytics({ routes }: { routes: SpotterRoute[] }) {
  const [demoMode, setDemoMode] = useState(false);

  const liveChartData: ChartRoute[] = routes.map((route) => ({
    route_id: route.route_id,
    name: route.name,
    averageRisk: route.metrics.average_risk,
    moderate: route.metrics.moderate_miles,
    high: route.metrics.high_miles,
    severe: route.metrics.severe_miles,
    noTravel: route.metrics.no_travel_miles,
    totalRiskMiles:
      route.metrics.moderate_miles +
      route.metrics.high_miles +
      route.metrics.severe_miles +
      route.metrics.no_travel_miles,
  }));
  const liveForecastData = (routes[0]?.checkpoints[0]?.hourly_forecast ?? [])
    .slice(0, 49)
    .map((forecast, hourIndex) => {
      const point: Record<string, string | number> = {
        time: new Date(forecast.time).toLocaleString([], {
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        }),
      };

      routes.forEach((route) => {
        const scores = route.checkpoints
          .map((checkpoint) => {
            const risk =
              checkpoint.hourly_forecast[hourIndex]?.risk.overall_risk;

            return risk ? riskScores[risk] : undefined;
          })
          .filter((score): score is number => score !== undefined);

        point[route.route_id] = scores.length
          ? Number(
              (
                scores.reduce((sum, score) => sum + score, 0) / scores.length
              ).toFixed(2),
            )
          : 0;
      });

      return point;
    });

  const chartData = demoMode ? demoRoutes : liveChartData;
  const forecastData = demoMode ? demoForecastData : liveForecastData;

  const chartRoutes = demoMode
    ? demoRoutes.map((route) => ({
        route_id: route.route_id,
        name: route.name,
      }))
    : routes;

  return (
    <section className="capitalio-dashboard space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="mt-1 text-2xl font-semibold">
            Route performance insights
          </h2>
          <p className="text-sm text-muted-foreground">
            Compare weather risk and driving performance across routes.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setDemoMode(false)}
            className={`rounded-lg border px-3 py-2 text-sm font-medium transition ${
              !demoMode
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-card text-muted-foreground"
            }`}
          >
            Live analysis
          </button>

          <button
            type="button"
            onClick={() => setDemoMode(true)}
            className={`rounded-lg border px-3 py-2 text-sm font-medium transition ${
              demoMode
                ? "border-primary bg-primary text-primary-foreground"
                : "border-border bg-card text-muted-foreground"
            }`}
          >
            Demo analytics
          </button>
        </div>
      </div>

      {demoMode && (
        <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-800 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-200">
          Demo mode: synthetic weather-risk data is displayed for chart testing.
          Live route and weather data are unchanged.
        </div>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        <DashboardCard className="flex flex-col gap-5">
          <DetailHeader
            title="Average route risk"
            subtitle="Risk score comparison across alternatives"
          >
            <DetailTag color="#00DA92">
              {demoMode ? "Demo data" : "Live analysis"}
            </DetailTag>
          </DetailHeader>

          <div className="h-72 min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid
                  stroke="var(--border)"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="name"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                />
                <YAxis
                  domain={[0, 4]}
                  ticks={[0, 1, 2, 3, 4]}
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                />
                <Tooltip
                  content={
                    <DashboardChartTooltip
                      names={{ averageRisk: "Average risk" }}
                      colors={{ averageRisk: "#00DA92" }}
                      valueFormatter={(value: number | string) =>
                        Number(value).toFixed(2)
                      }
                    />
                  }
                />
                <Bar
                  dataKey="averageRisk"
                  name="Average risk"
                  fill="#00DA92"
                  radius={[6, 6, 0, 0]}
                  activeBar={{ fill: "#00B87A" }}
                >
                  <LabelList
                    dataKey="averageRisk"
                    position="top"
                    formatter={(value: number | string) =>
                      Number(value).toFixed(2)
                    }
                    fill="var(--foreground)"
                    fontSize={12}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </DashboardCard>

        <DashboardCard className="flex flex-col gap-5">
          <DetailHeader
            title="Risk distance"
            subtitle="Distance by weather-risk category for each route"
          >
            <DetailTag color="#4778E8">Route comparison</DetailTag>
          </DetailHeader>

          <div className="flex flex-wrap gap-4">
            {legend.map((item) => (
              <div
                key={item.label}
                className="flex items-center gap-2 text-xs text-muted-foreground"
              >
                <ChartMarker color={item.color} className="size-2.5" />
                {item.label}
              </div>
            ))}
          </div>

          <div className="h-72 min-w-0">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid
                  stroke="var(--border)"
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="name"
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                />
                <YAxis
                  axisLine={false}
                  tickLine={false}
                  tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
                  tickFormatter={(value: number) => `${value} mi`}
                />
                <Tooltip
                  content={
                    <DashboardChartTooltip
                      names={{
                        moderate: "Moderate miles",
                        high: "High-risk miles",
                        severe: "Severe miles",
                        noTravel: "No-travel miles",
                      }}
                      colors={{
                        moderate: "#EAB308",
                        high: "#FF7A00",
                        severe: "#E10B05",
                        noTravel: "#7F1D1D",
                      }}
                      valueFormatter={(value: number | string) =>
                        `${Number(value).toFixed(1)} mi`
                      }
                    />
                  }
                />

                <Bar dataKey="moderate" stackId="risk" fill="#EAB308" />
                <Bar dataKey="high" stackId="risk" fill="#FF7A00" />
                <Bar dataKey="severe" stackId="risk" fill="#E10B05" />
                <Bar
                  dataKey="noTravel"
                  stackId="risk"
                  fill="#7F1D1D"
                  radius={[5, 5, 0, 0]}
                >
                  <LabelList
                    dataKey="totalRiskMiles"
                    position="top"
                    formatter={(value: number | string) =>
                      `${Number(value).toFixed(1)} mi`
                    }
                    fill="var(--foreground)"
                    fontSize={12}
                  />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </DashboardCard>
      </div>

      <DashboardCard className="flex flex-col gap-5">
        <DetailHeader
          title="Hourly weather risk forecast"
          subtitle="Average weather-risk score across all route checkpoints over time"
        >
          <DetailTag color="#00DA92">
            {demoMode
              ? "Simulated 48-hour forecast"
              : "48-hour forecast analysis"}
          </DetailTag>
        </DetailHeader>

        <div className="h-72 min-w-0">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={forecastData}>
              <CartesianGrid
                stroke="var(--border)"
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="time"
                interval={11}
                axisLine={false}
                tickLine={false}
                tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
              />
              <YAxis
                domain={[0, 4]}
                ticks={[0, 1, 2, 3, 4]}
                allowDecimals={false}
                axisLine={false}
                tickLine={false}
                tick={{ fill: "var(--muted-foreground)", fontSize: 12 }}
              />
              <Tooltip
                labelFormatter={(label: string | number) =>
                  `Forecast time: ${label}`
                }
                formatter={(value: number | string, name: string | number) => [
                  `${Number(value).toFixed(2)} / 4`,
                  name,
                ]}
                contentStyle={{
                  backgroundColor: "var(--card)",
                  border: "1px solid var(--border)",
                  borderRadius: "10px",
                  color: "var(--foreground)",
                  fontSize: "12px",
                }}
              />
              {chartRoutes.map((route, index) => (
                <Line
                  key={route.route_id}
                  type="monotone"
                  dataKey={route.route_id}
                  name={route.name}
                  stroke={["#00DA92", "#4778E8", "#9B5DE5"][index % 3]}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 5 }}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </DashboardCard>
    </section>
  );
}
