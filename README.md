# Spotter — Weather-Aware Truck Routing

**An intelligent truck routing platform that evaluates weather conditions, cargo weight, and travel time to recommend safer routes for truck drivers.**

Spotter is a full-stack web application designed to help truck drivers make informed route decisions by analyzing weather conditions along their journeys. Instead of selecting routes based only on distance or travel time, Spotter evaluates weather-related risks at multiple checkpoints and recommends routes based on safety.

## Key Features

- **Multi-Route Generation:** Generates up to three alternative routes between an origin and destination, depending on routing provider availability.
- **Weather-Aware Routing:** Retrieves hourly weather forecasts along the available routes.
- **Checkpoint-Based Analysis:** Evaluates weather conditions at configurable distance intervals of 10, 25, or 50 miles.
- **ETA-Based Weather Analysis:** Associates forecast conditions with the estimated arrival time at each checkpoint.
- **Load-Aware Risk Assessment:** Considers truck cargo weight when evaluating weather-related driving risks.
- **Intelligent Route Recommendation:** Ranks available routes based on severe weather exposure, high-risk exposure, average risk, and travel time.
- **Interactive Map:** Displays route alternatives, checkpoints, risk levels, and route information.
- **Weather Heatmap:** Visualizes weather conditions along the route corridor.
- **48-Hour Forecast Timeline:** Allows users to explore forecast conditions across the next 48 hours.
- **Route Analytics:** Presents route risk summaries and weather-related insights.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS |
| Mapping | MapLibre GL JS |
| Map Tiles | OpenFreeMap, Esri World Imagery |
| Backend | Python, Django, Django REST Framework |
| Routing | MapMap API |
| Weather Data | WeatherAPI.com |
| Geocoding | OpenStreetMap Nominatim |
| Database | SQLite locally; database configured through `DATABASE_URL` in production |
| Caching | Redis |
| Static File Serving | WhiteNoise |
| Testing | Django Test Framework, TypeScript |

## Application Architecture

The application follows a frontend-backend architecture.

```text
                         SPOTTER
                            |
                 +----------+----------+
                 |                     |
              FRONTEND               BACKEND
                 |                     |
           React + Vite              Django
                 |                     |
            User Inputs             REST APIs
                 |                     |
                 |          +----------+----------+
                 |          |          |          |
                 |       Routing    Weather    Risk Engine
                 |          |          |          |
                 |       MapMap    WeatherAPI   Risk Rules
                 |          |          |          |
                 +----------+----------+----------+
                            |
                     Route Analysis
                            |
                  Route Recommendation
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
git clone https://github.com/ShravniJehurkar/Spotter.git
cd Spotter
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

Create a `.env` file inside the `backend` directory and configure the required environment variables.

```env
DJANGO_SECRET_KEY=your_django_secret_key
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173

WEATHERAPI_KEY=your_weatherapi_key
MAPMAP_API_KEY=your_mapmap_api_key

REDIS_URL=your_redis_url
```

`DATABASE_URL` is optional for local development. When configured, Django uses the database specified by that URL; otherwise, it uses SQLite.

**Important:** Replace the placeholder values with your own credentials. Never commit `.env` files or expose API keys in the repository.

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

Health check:

`http://127.0.0.1:8000/api/health/`

### 3. Set Up the Frontend

Open another terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create a `.env` file inside `frontend`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api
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

## External Data Sources and Integrations

- **MapMap API:** Provides route generation and alternative route information.
- **WeatherAPI.com:** Supplies hourly weather forecasts used for checkpoint analysis and the 48-hour forecast timeline.
- **OpenStreetMap Nominatim:** Provides geographic search and geocoding.
- **OpenFreeMap:** Provides map tiles for interactive route visualization.
- **Esri World Imagery:** Provides satellite map imagery.

Service availability, route alternatives, and forecast coverage depend on the respective providers and their API limits.

## Deployment

Spotter is deployed using Render.

| Component | Deployment |
|---|---|
| Frontend | [Spotter Web Application](https://spotter-1-49a5.onrender.com/) |
| Backend | [Spotter Backend](https://spotter-backend-cer4.onrender.com/) |
| Backend Health Check | [API Health](https://spotter-backend-cer4.onrender.com/api/health/) |

The frontend communicates with the deployed backend through the `VITE_API_BASE_URL` environment variable.

Production configuration uses environment variables for Django settings, external API credentials, database connectivity