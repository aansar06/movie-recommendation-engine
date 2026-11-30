<div align="center">

# Movie Recommendation Engine

[![Python](https://img.shields.io/badge/Python-Data%20%26%20API-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react&logoColor=111827)](https://react.dev/)
[![TMDB](https://img.shields.io/badge/Data-TMDB-01B4E4)](https://www.themoviedb.org/)

**Discover movies, save favorites, and receive personalized recommendations based on your tastes.**

</div>

## Project Objective

The Movie Recommendation Engine helps users find movies similar to titles they already enjoy. It combines TMDB movie data with a content-based recommendation method built from genres, descriptions, cast, and directors.

The app provides:

- Movie browsing and live TMDB search
- A personalized liked-movies collection
- Content-based recommendations generated from liked titles
- Ranked poster results with an interactive recommendation progress display

A browser session cookie identifies the visitor, allowing likes to remain separate without requiring account registration.

## Application Screenshots

### Home: Browse Popular Movies

The Home tab loads popular movies from TMDB and presents each title as a poster card with a Like control.

![Home page displaying popular movie posters and Like buttons](docs/screenshots/01-home-popular.png)

### Search: Find Movies by Title

The search field queries TMDB and refreshes the movie grid with matching titles. This gives the recommender additional movies that the user can discover and like.

![Searching for movies and viewing TMDB search results](docs/screenshots/02-search.png)

### Liked Movies: Build a Taste Profile

Liked titles appear in a dedicated view. The user can remove a movie with the Unlike control, updating the data used to build future recommendations.

![Liked Movies page showing saved titles and poster images](docs/screenshots/03-liked-movies.png)

### Recommendations: Ranked Results

The Recommendations tab uses Server-Sent Events to show progress and then presents up to ten ranked movies. Each result includes a numbered ranking badge and movie poster.

![Top ten recommended movies ranked and displayed as poster cards](docs/screenshots/04-recommendations.png)

## How the System Works

```mermaid
flowchart LR
    Browser[React Frontend] -->|Session cookie and HTTP| API[FastAPI Backend]
    Browser -->|TMDB search and popular movies| TMDB[TMDB API]
    API -->|Movie details and poster paths| TMDB
    API --> DB[(SQLite or PostgreSQL)]
    API --> Vector[TF-IDF Movie Features]
    Vector --> Ranker[User Profile + Cosine Similarity]
    Ranker --> Browser
```

The React frontend manages tabs, movie grids, likes, and streamed recommendation progress. The FastAPI backend creates browser sessions, stores movies and likes, builds TF-IDF vectors, and ranks candidate movies.

## Recommendation Method

The recommender converts each catalog movie's combined genres, overview, cast, and director into a text feature string. `TfidfVectorizer` removes English stop words and creates a sparse text vector for each movie.

For a user with liked movies:

1. Find liked movies that exist in the vectorized catalog.
2. Average their TF-IDF vectors into one taste-profile vector.
3. Score every catalog movie using cosine similarity through `linear_kernel`.
4. Exclude already-liked titles.
5. Rank and return up to ten recommendations.

The recommendation endpoint uses efficient top-k selection with `numpy.argpartition`, so it can identify leading candidates without fully sorting every catalog score.

## Implementation

The project is organized as a Python backend and React frontend:

- `backend/app.py` contains the API, database models, TMDB integration, TF-IDF pipeline, and recommendation logic.
- `backend/tmdb_metadata.csv` seeds an empty database with the movie catalog.
- `frontend-react/src/App.jsx` provides the three-tab application shell.
- `frontend-react/src/pages/` contains Home, Liked Movies, and Recommendations screens.
- `frontend-react/src/store/AppContext.jsx` centralizes application state, optimistic likes, and SSE progress handling.
- `frontend-react/src/api.js` contains backend HTTP requests.
- `frontend-react/src/components/MovieCard.jsx` renders searchable movie cards and Like controls.

The recommendation screen uses `/api/recommended/stream`. The backend emits progress stages, and the frontend closes the stream after the final result or an error.

## Development Challenges

### Database and connection management

The backend supports SQLite for local development and PostgreSQL in hosted environments. PostgreSQL connection handling uses `NullPool` so database connections are released instead of being retained by an unnecessary SQLAlchemy pool.

### Efficient recommendation updates

The in-memory TF-IDF matrix is persisted to `movie_vectors` and reloaded on startup. This avoids rebuilding every vector for every process start and keeps recommendation calculation dependent on the content profile rather than repeated network work.

### Concurrent recommendation writes

PostgreSQL uses an atomic upsert for precomputed recommendation rows. This prevents rapid, concurrent user interactions from creating conflicting writes. The SQLite path uses a plain in-process ORM update because it is intended for single-process local development.

### Responsive user interaction

Likes and unlikes update immediately in the React interface. If a network request fails, the frontend restores the previous liked state. The Liked and Recommendations views are kept separate so stale recommendation results can be refreshed after a user changes likes.

## Tools and Technologies

- **Python:** API, database access, data processing, TF-IDF, cosine similarity
- **FastAPI:** REST endpoints and Server-Sent Events
- **React:** Tabbed interface and state-driven UI
- **Vite:** Frontend development and builds
- **Tailwind CSS:** Utility-based styling
- **SQLAlchemy:** SQLite/PostgreSQL database access
- **pandas, NumPy, SciPy, scikit-learn:** Movie data and recommendation computation
- **TMDB API:** Movie search, catalog data, and poster URLs

## Outcomes and Current Limitations

The application currently provides an end-to-end content-based recommendation flow: users browse or search movies, like titles, review them, and generate ranked recommendations.

The main limitations are:

- Recommendations rely on text features rather than ratings or collaborative filtering.
- A liked movie outside the existing catalog may need the catalog vectors to be refreshed before it is available in recommendation calculations.
- The repository does not currently include formal evaluation metrics or a comparison against a baseline recommender.
- The project should follow TMDB attribution and API terms for public deployment.
- Secrets and API keys must remain outside source control.

## Local Setup

### Requirements

- Python 3.10 or later
- Node.js and npm
- A TMDB API key

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create `backend/.env`:

```dotenv
TMDB_API_KEY=your_tmdb_api_key
# Optional PostgreSQL URL:
# SUPABASE_DATABASE_URL=postgresql://user:password@localhost:5432/movie_recommender
```

Start the API:

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

The application uses SQLite by default when no database URL is configured.

### Frontend

In a second terminal:

```bash
cd frontend-react
npm install
```

Create `frontend-react/.env.local`:

```dotenv
VITE_TMDB_API_KEY=your_tmdb_api_key
```

Start the frontend:

```bash
npm run dev
```

Open the Vite URL, usually `http://localhost:5173`.

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/search?query=...` | Search TMDB movies |
| `GET /api/popular?page=1` | Retrieve popular TMDB movies |
| `POST /api/like` | Like a movie for the browser session |
| `POST /api/unlike` | Unlike a movie |
| `GET /api/liked` | List liked movies |
| `GET /api/recommended` | Return stored or fallback recommendations |
| `GET /api/recommended/stream` | Stream progress and recommendation results |

## Credits

Movie metadata and poster images are provided by [The Movie Database (TMDB)](https://www.themoviedb.org/). This project is not endorsed or certified by TMDB. Add the required TMDB attribution and logo before public deployment.
