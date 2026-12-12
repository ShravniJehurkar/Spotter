# Spotter — Weather-Aware Truck Routing

**An intelligent truck routing platform that evaluates weather conditions, cargo weight, and travel time to recommend safer routes for truck drivers.**

Spotter is a full-stack web application designed to help truck drivers make informed route decisions by analyzing weather conditions along their journeys. Instead of selecting routes based only on distance or travel time, Spotter evaluates weather-related risks at multiple checkpoints and recommends routes based on safety.

## Key Features

- **Multi-Route Generation:** Generates up to three alternative routes between an origin and destination.
- **Weather-Aware Routing:** Retrieves weather forecasts along the selected routes.
- **Checkpoint-Based Analysis:** Evaluates weather conditions at configurable distance intervals of 10, 25, or 50 miles.
- **ETA-Based Weather Analysis:** Associates forecast conditions with the estimated arrival time at each checkpoint.
- **Load-Aware Risk Assessment:** Considers truck cargo weight when evaluating weather-related driving risks.
- **Intelligent Route Recommendation:** Ranks available routes based on severe weather exposure, high-risk exposure, average risk, and travel time.
- **Interactive Map:** Displays route alternatives, checkpoints, risk levels, and route information.
- **Weather Heatmap:** Visualizes weather conditions along the route corridor.
- **48-Hour Forecast Timeline:** Allows users to explore forecast conditions from departure through the next 48 hours.
- **Route Analytics:** Presents route risk summaries and weather-related insights.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS |
| Mapping | MapLibre GL JS |
| Map Tiles | OpenFreeMap, Esri World Imagery |
| Backend | Python, Django, Django REST Framework |
| Routing | Valhalla |
| Weather Data | Open-Meteo |
| Geocoding | OpenStreetMap Nominatim |
| Database | SQLite |
| Testing | Django Test Framework, TypeScript |

## Application Architecture

The application follows a frontend-backend architecture.

```text
                 SPOTTER
                    |
          +---------+---------+
          |                   |
       FRONTEND             BACKEND
          |                   |
     React + Vite           Django
          |                   |
     User Inputs          REST APIs
          |                   |
          |          +--------+--------+
          |          |        |        |
          |       Routing  Weather   Risk Engine
          |          |        |        |
          |       Valhalla Open-Meteo  Risk Rules
          |          |        |        |
          +----------+--------+--------+
                    |
             Route Analysis
                    |
          Recommended Safe Route
                    |
             Interactive Map
```

## Risk Assessment

Spotter evaluates weather severity using predefined thresholds and incorporates truck cargo weight into the assessment.

### Wind Risk

| Wind Speed | Risk Level |
|---|---|
| Below 25 mph | Low |
| 25–34 mph | Moderate |
| 35–44 mph | High |
| 45–54 mph | Severe |
| 55 mph or above | No Travel |

### Rainfall Risk

| Rainfall Intensity | Risk Level |
|---|---|
| Below 0.10 in/hr | Low |
| 0.10–0.25 in/hr | Moderate |
| 0.25–0.50 in/hr | High |
| 0.50–1.00 in/hr | Severe |
| Above 1.00 in/hr | No Travel |

### Snowfall Risk

| Snowfall Intensity | Risk Level |
|---|---|
| Below 0.5 in/hr | Low |
| 0.5–1.0 in/hr | Moderate |
| 1.0–2.0 in/hr | High |
| 2.0–3.0 in/hr | Severe |
| Above 3.0 in/hr | No Travel |

### Cargo Weight Rules

Additional restrictions are applied based on truck load weight:

- Wind speeds of 55 mph or above result in No Travel for all loads.
- Wind speeds of 45–54 mph result in No Travel when cargo weight exceeds 30,000 lbs.
- Wind speeds of 35–44 mph result in Severe risk when cargo weight exceeds 40,000 lbs.

### Route Ranking

Available routes are ranked using the following priorities, in order:

1. Fewest Severe-risk miles.
2. Fewest High-risk miles.
3. Lowest average risk.
4. Shortest travel time.

## Project Structure

```text
spotter/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── pages/
│   │   ├── spotter/
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── public/
│   ├── package.json
│   └── vite.config.ts
│
├── backend/
│   ├── config/
│   ├── routing/
│   ├── weather/
│   ├── risk_engine/
│   ├── trips/
│   ├── manage.py
│   └── requirements.txt
│
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12
- Node.js and npm
- Git

### 1. Clone the Repository

```bash
git clone <https://github.com/ShravniJehurkar/Spotter.git>
cd spotter
```

### 2. Set Up the Backend

Navigate to the backend directory:

```bash
cd backend
```

Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Apply database migrations:

```bash
python manage.py migrate
```

Start the Django development server:

```bash
python manage.py runserver
```

Backend runs at:

`http://127.0.0.1:8000/`

### 3. Set Up the Frontend

Open another terminal:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Start the development server:

```bash
npm run dev
```

Frontend runs at:

`http://localhost:5173/`

### 4. Production Build

To generate the frontend production build:

```bash
npm run build
```

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health/` | Backend health check |
| GET | `/api/routes/search/` | Route search |
| POST | `/api/routes/analyze/` | Route and weather risk analysis |

The backend integrates routing, weather forecasting, checkpoint processing, and risk evaluation to generate route recommendations.

## External Data Sources

Spotter uses the following services:

- **Valhalla:** Route generation and alternative route information.
- **Open-Meteo:** Weather forecasts and hourly weather data.
- **OpenStreetMap Nominatim:** Geographic search and geocoding.
- **OpenFreeMap:** Map visualization and road map tiles.
- **Esri World Imagery:** Satellite map imagery.

These integrations use publicly accessible services. Availability and forecast coverage depend on the respective providers.

## Testing

Run backend tests:

```bash
cd backend
python manage.py test
```

Run frontend type checking and production build:

```bash
cd frontend
npm run build
```

## Design Goals

Spotter is designed around three primary objectives:

1. **Safety First:** Prioritize weather-related driving safety over simply choosing the shortest route.
2. **Data-Driven Decisions:** Combine route information, weather forecasts, cargo weight, and estimated arrival times.
3. **Actionable Visualization:** Present route risks and forecast information through an interactive map and clear analytics.

## Future Improvements

- Historical weather-based route analysis.
- More advanced predictive risk modeling.
- Additional routing and weather data providers.
- Automated route monitoring and weather alerts.
- Expanded truck-specific safety constraints.