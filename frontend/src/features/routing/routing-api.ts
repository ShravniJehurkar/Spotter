const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api";

export interface RouteSearchRequest {
  origin: string;
  destination: string;
  departure_time: string;
  load_weight: number;
  interval_miles: 10 | 25 | 50;
}

export async function analyzeRoutes(
  request: RouteSearchRequest,
) {
  const response = await fetch(`${API_BASE_URL}/routes/analyze/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    const message = await response.text();
    throw new Error(`Route analysis failed: ${message}`);
  }

  return response.json();
}
