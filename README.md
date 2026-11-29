# Movie Recommendation Engine

A full-stack movie discovery app that lets you browse or search TMDB movies, save favorites, and generate recommendations from the content of the movies you like. It combines a **FastAPI** backend, a **React** frontend, **scikit-learn TF-IDF** features, cosine similarity, and a database-backed catalog.

> **Project status:** This is a portfolio project. The README describes the implementation currently present in this repository; deployment, automated test coverage, and recommendation-quality evaluation results are not claimed here.

## Project goal

The project explores a practical recommendation question: given a person's liked movies, which other movies in the catalog have similar content? Rather than returning only a generic popular list, the app builds a profile from liked titles and ranks candidate movies by textual feature similarity.

The current experience has three main areas:

- **Home:** browse popular movies or search for a title, then like or unlike it.
- **Your Liked Movies:** review saved titles and remove likes.
- **Generate Recommendations:** ask the backend to calculate a personalized top-ten list and watch a streamed progress indicator.

A browser session cookie identifies a visitor's saved likes. The frontend and backend communicate through HTTP endpoints, while TMDB provides movie search, popular titles, movie details, and poster images.

## Screenshots and visual walkthrough

Screenshots are not in the repository yet. Add genuine captures of the running application in `docs/screenshots/` and replace the image paths below. Recommended captures: the Home page with movie posters and search, the Liked Movies page showing saved titles, and the Recommendations page showing its progress indicator and results. Use application screenshots or annotated workflow images—not source-code-only captures.

<!-- TODO: Add genuine application screenshots before considering the visual portion of the project README complete.
     Save images under docs/screenshots/ and uncomment/update these examples:
     ![Home page showing movie search and browse results](docs/screenshots/home.png)
     ![Liked movies page](docs/screenshots/liked-movies.png)
     ![Recommendation progress and results](docs/screenshots/recommendations.png)
-->

### How the parts fit together

```mermaid
flowchart LR
    Browser[React app: browse, search, likes] -->|HTTP + session cookie| API[FastAPI]
    Browser -->|TMDB API key from VITE_TMDB_API_KEY| TMDB[TMDB API]
    API -->|movie details and search| TMDB
    API --> DB[(SQLite locally or PostgreSQL)]
    API -->|TF-IDF vectors + cosine similarity| Ranker[Personalized top 10]
    Ranker --> Browser
```

The frontend calls backend endpoints for liked movies and recommendation generation. The Home page also queries TMDB from the browser using `VITE_TMDB_API_KEY`; the backend uses `TMDB_API_KEY` for its TMDB requests. The backend sets an HTTP-only session cookie and uses it to scope likes to a browser session.

## Recommendation method

The backend combines each catalog movie's **genres, overview, cast, and director** into a text feature string. `TfidfVectorizer` turns those text fields into sparse vectors, with English stop words removed. For a visitor with liked, vectorized movies, the backend averages their vectors into one taste-profile vector and scores catalog titles with cosine similarity (`linear_kernel` on the normalized TF-IDF vectors).

The result assembly:

1. Builds the user's profile from their liked movies that are in the vectorized catalog.
2. Scores catalog titles against that profile.
3. Ranks candidates, excluding titles the user already likes.
4. Returns up to ten titles with TMDB poster URLs when available.

Top-k selection uses `numpy.argpartition` to find candidates before sorting that smaller set. If there are no likes or no usable vectors, the recommendation response is empty and the UI presents its empty state. A movie liked from TMDB that is not already stored is added to the database; it will be available to the recommender after the catalog vectors are refreshed.

## Implementation and development process

The code is split between `backend/` and `frontend-react/`:

- `backend/app.py` defines FastAPI routes, database models, the browser-session cookie, TMDB requests, catalog seeding, vector creation/loading, and recommendation ranking.
- `backend/tmdb_metadata.csv` provides the local catalog seed when the database is empty.
- `frontend-react/src/App.jsx` provides the tab navigation and application shell.
- `frontend-react/src/pages/` contains the Home, Liked Movies, and Recommendations screens.
- `frontend-react/src/store/AppContext.jsx` centralizes loading and UI state, optimistic like/unlike updates, and streamed recommendation progress.
- `frontend-react/src/api.js` contains browser-to-backend calls; `frontend-react/src/components/MovieCard.jsx` renders a movie and its like control.

The recommendation screen opens a Server-Sent Events stream at `/api/recommended/stream`. The backend emits named progress messages and the final movie list; the frontend updates its progress bar as events arrive and closes the stream when it completes or fails. The small waits between progress events make the stages visible in the interface; they are presentation pacing, not a measured percentage of computational work.

The implementation evolved as the recommendation flow was refined: vector data is persisted and reloaded into an in-memory sparse matrix; user profiles are computed from a mean vector; top-k ranking avoids sorting the entire catalog; and recommendation generation is available as an on-demand stream. The repository history records these implementation changes.

## Tools and technologies

- **Backend:** Python, FastAPI, Uvicorn, SQLAlchemy, pandas, NumPy, SciPy, scikit-learn
- **Frontend:** JavaScript, React, Vite, Tailwind CSS
- **Data and services:** TMDB API, SQLite for the default local database, PostgreSQL support through SQLAlchemy
- **Communication:** JSON HTTP endpoints, browser session cookies, Server-Sent Events (SSE)

## Outcomes and current limitations

The current code provides a working application flow for browsing/searching titles, liking and unliking movies, viewing saved likes, and requesting a content-based recommendation list. TF-IDF vectors are persisted in the `movie_vectors` table and reconstructed on startup when available, avoiding a full vector rebuild on every process start.

Current limitations worth disclosing:

- The feature model uses text fields and does not include collaborative filtering, ratings, or a trained user model.
- Recommendations are limited to movies with vectors in the local catalog; an out-of-catalog title is not automatically vectorized at like time.
- The backend's `/api/recommended` endpoint can return a stored recommendation row, while the frontend's progress view uses `/api/recommended/stream` to compute a list on demand.
- The project has no documented evaluation metrics or automated test suite in the current repository; recommendation quality has not been quantified here.
- TMDB credentials must be configured locally and must never be committed. TMDB attribution and API terms should be followed if the app is publicly deployed.

## Run locally

### Requirements

- Python 3.10 or later (use a version compatible with the installed dependencies)
- Node.js and npm
- A TMDB API key

### 1. Configure the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env` and set your own key. The backend defaults to SQLite at `backend/app.db`; set a PostgreSQL connection URL if you want to use PostgreSQL.

```dotenv
TMDB_API_KEY=your_tmdb_api_key
# Optional; defaults to SQLite when neither database variable is set:
# DATABASE_URL=postgresql://user:password@localhost:5432/movie_recommender
# Or use SUPABASE_DATABASE_URL for a Supabase PostgreSQL connection.
```

Start the API from the `backend/` directory:

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

At startup the API creates its tables, seeds an empty database from `tmdb_metadata.csv` when that file is present, and loads or builds the movie vectors.

### 2. Configure and run the frontend

In a second terminal:

```bash
cd frontend-react
npm install
```

Create `frontend-react/.env.local` with the TMDB key used by the browser-side Home search and popular-movie browsing:

```dotenv
VITE_TMDB_API_KEY=your_tmdb_api_key
```

Start Vite:

```bash
npm run dev
```

Open the local URL printed by Vite (typically `http://localhost:5173`). The frontend expects the API at port `8000`; the backend's default CORS origins include `localhost:5173` and `127.0.0.1:5173`.

## API overview

| Endpoint | Purpose |
| --- | --- |
| `GET /api/search?query=...` | Search TMDB through the backend |
| `GET /api/popular?page=1` | Retrieve a page of popular TMDB movies |
| `POST /api/like` | Save a movie for the current browser session |
| `POST /api/unlike` | Remove a movie from the current browser session |
| `GET /api/liked` | Get saved movies for the current browser session |
| `GET /api/recommended` | Return stored recommendations or compute a fallback list |
| `GET /api/recommended/stream` | Stream recommendation progress and the resulting list using SSE |

## Credits and attribution

Movie metadata and poster images are provided by [The Movie Database (TMDB)](https://www.themoviedb.org/). This project is not endorsed or certified by TMDB. Add the required TMDB attribution and logo to the application if deploying or presenting it publicly, in accordance with TMDB's current API terms.
