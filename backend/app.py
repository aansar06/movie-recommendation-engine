import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv
import asyncio
import json
from fastapi import Body, Depends, FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import Session, relationship, sessionmaker
from sqlalchemy.pool import NullPool

try:
    from sqlalchemy.dialects.postgresql import JSONB, insert as pg_insert
except Exception:  # pragma: no cover - fallback for SQLite
    from sqlalchemy import JSON as JSONB
    pg_insert = None

# ---------------------------------------------------------------------------
# Environment & configuration
# ---------------------------------------------------------------------------

load_dotenv()
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"
TMDB_BASE_URL = "https://api.themoviedb.org/3"

DATABASE_URL = (
    os.getenv("SUPABASE_DATABASE_URL") or os.getenv("DATABASE_URL") or "sqlite:///./app.db"
)
USING_SQLITE = DATABASE_URL.startswith("sqlite")

DEFAULT_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in (os.getenv("FRONTEND_ORIGINS") or DEFAULT_ORIGINS).split(",")
    if origin.strip()
]

SESSION_COOKIE_NAME = "session_id"
SESSION_COOKIE_MAX_AGE = 60 * 60 * 24 * 30  # 30 days

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Database models & session
# ---------------------------------------------------------------------------

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if USING_SQLITE else {},
    poolclass=None if USING_SQLITE else NullPool,
    pool_pre_ping=USING_SQLITE,  # NullPool has no pool to ping
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


class UserSession(Base):
    __tablename__ = "user_sessions"
    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Movie(Base):
    __tablename__ = "movies"
    id = Column(Integer, primary_key=True, index=True)
    tmdb_id = Column(Integer, unique=True, index=True)
    title = Column(String, index=True)
    genres = Column(Text)
    overview = Column(Text)
    cast = Column(Text)
    director = Column(String)
    poster_path = Column(String)
    combined_features = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    vectors = relationship("MovieVector", back_populates="movie", cascade="all, delete-orphan")


class MovieVector(Base):
    __tablename__ = "movie_vectors"
    movie_id = Column(Integer, ForeignKey("movies.id"), primary_key=True)
    indices = Column(JSONB)
    data = Column(JSONB)
    vector_dim = Column(Integer)
    vector_version = Column(Integer, default=1)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    movie = relationship("Movie", back_populates="vectors")


class Like(Base):
    __tablename__ = "likes"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, ForeignKey("user_sessions.id"))
    movie_id = Column(Integer, ForeignKey("movies.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("user_id", "movie_id", name="uq_user_movie"),)
    movie = relationship("Movie")


class UserRecommendation(Base):
    """Precomputed per-user recommendation list. Written by background task, read by /api/recommended."""
    __tablename__ = "user_recommendations"
    user_id = Column(String, ForeignKey("user_sessions.id", ondelete="CASCADE"), primary_key=True)
    recommendations = Column(JSONB, nullable=False)  # [{id, title, poster}, ...]
    computed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    vector_version = Column(Integer, nullable=False, default=0)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_or_create_session_id(
    request: Request, response: Response, db: Session = Depends(get_db)
) -> str:
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_id:
        session_id = str(uuid.uuid4())
        response.set_cookie(
            SESSION_COOKIE_NAME,
            session_id,
            httponly=True,
            samesite="lax",
            max_age=SESSION_COOKIE_MAX_AGE,
        )
    if not db.get(UserSession, session_id):
        db.add(UserSession(id=session_id))
        db.commit()
    return session_id


# ---------------------------------------------------------------------------
# In-memory vector cache (performance cache — DB is source of truth)
# ---------------------------------------------------------------------------

vectorizer = TfidfVectorizer(stop_words="english")
tfidf_matrix = None
movies_df = pd.DataFrame()
movie_id_to_idx = {}
vector_version = 0

BASE_DIR = Path(__file__).resolve().parent


def fetch_poster_path(tmbdid: int) -> Optional[str]:
    url = f"{TMDB_BASE_URL}/movie/{tmbdid}?api_key={TMDB_API_KEY}"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        return data.get("poster_path")
    return None


def combine_features(genres: str, overview: str, cast: str, director: str) -> str:
    return f"{genres or ''} {overview or ''} {cast or ''} {director or ''}"


def seed_movies_if_empty(db: Session):
    csv_path = BASE_DIR / "tmdb_metadata.csv"
    if not csv_path.exists():
        return

    existing_tmdb_ids = {mid for (mid,) in db.query(Movie.tmdb_id).all()}
    seen_tmdb_ids = set(existing_tmdb_ids)
    raw_df = pd.read_csv(csv_path)
    movies_to_insert = []
    for _, row in raw_df.iterrows():
        tmdb_id = int(row["tmdbId"])
        if tmdb_id in seen_tmdb_ids:
            continue  # skip duplicates already in DB or within the CSV
        seen_tmdb_ids.add(tmdb_id)
        combined = combine_features(
            row.get("genres", ""), row.get("overview", ""), row.get("cast", ""), row.get("director", "")
        )
        movies_to_insert.append(
            Movie(
                tmdb_id=tmdb_id,
                title=row.get("title", ""),
                genres=str(row.get("genres", "")),
                overview=str(row.get("overview", "")),
                cast=str(row.get("cast", "")),
                director=str(row.get("director", "")),
                combined_features=combined,
            )
        )
    if movies_to_insert:
        db.bulk_save_objects(movies_to_insert)
        db.commit()


def refresh_global_vectors(db: Session):
    """Recompute TF-IDF vectors from all movies and persist to movie_vectors.

    This is a global, infrequent operation — run at cold startup (empty DB)
    or when the movie catalog grows. NOT called on individual likes.
    """
    global tfidf_matrix, movies_df, movie_id_to_idx, vectorizer, vector_version

    movies = db.query(Movie).all()
    if not movies:
        tfidf_matrix = None
        movies_df = pd.DataFrame()
        movie_id_to_idx = {}
        return

    movies_df = pd.DataFrame(
        [
            {
                "movie_id": m.id,
                "tmdb_id": m.tmdb_id,
                "title": m.title,
                "combined_features": m.combined_features or "",
                "poster_path": m.poster_path,
            }
            for m in movies
        ]
    )

    vectorizer = TfidfVectorizer(stop_words="english")
    tfidf_matrix = vectorizer.fit_transform(movies_df["combined_features"].fillna(""))
    movie_id_to_idx = {row.movie_id: idx for idx, row in movies_df.iterrows()}
    vector_version += 1

    db.query(MovieVector).delete()
    db.commit()
    to_store = []
    vector_dim = tfidf_matrix.shape[1]
    for idx, row in movies_df.iterrows():
        tfidf_row = tfidf_matrix.getrow(idx)
        to_store.append(
            MovieVector(
                movie_id=row.movie_id,
                indices=tfidf_row.indices.tolist(),
                data=tfidf_row.data.tolist(),
                vector_dim=vector_dim,
                vector_version=vector_version,
            )
        )
    if to_store:
        db.bulk_save_objects(to_store)
        db.commit()


def load_vectors_into_cache(db: Session):
    """Load persisted TF-IDF vectors from movie_vectors into memory.

    On a warm restart (movie_vectors already populated) this avoids
    recomputing TF-IDF from scratch. On a cold start (empty table) it
    falls back to refresh_global_vectors which builds and persists them.
    """
    global tfidf_matrix, movies_df, movie_id_to_idx, vector_version

    stored_vectors = db.query(MovieVector).all()
    if not stored_vectors:
        # Cold start — build vectors from scratch, which also populates movie_vectors
        refresh_global_vectors(db)
        return

    movies = db.query(Movie).all()
    if not movies:
        return

    movies_df = pd.DataFrame(
        [
            {
                "movie_id": m.id,
                "tmdb_id": m.tmdb_id,
                "title": m.title,
                "poster_path": m.poster_path,
            }
            for m in movies
        ]
    )

    vector_map = {v.movie_id: v for v in stored_vectors}
    vector_dim = stored_vectors[0].vector_dim

    # Reconstruct the full sparse CSR matrix from stored indices/data
    all_indices: list = []
    all_data: list = []
    indptr = [0]

    for _, row in movies_df.iterrows():
        mv = vector_map.get(row["movie_id"])
        if mv and mv.indices is not None and mv.data is not None:
            all_indices.extend(mv.indices)
            all_data.extend(mv.data)
        indptr.append(len(all_indices))

    tfidf_matrix = csr_matrix(
        (
            np.array(all_data, dtype=np.float64),
            np.array(all_indices, dtype=np.int32),
            np.array(indptr, dtype=np.int32),
        ),
        shape=(len(movies_df), vector_dim),
    )
    movie_id_to_idx = {row.movie_id: idx for idx, row in movies_df.iterrows()}
    vector_version = max(v.vector_version for v in stored_vectors)


def get_recommendations_live(db: Session, session_id: str, top_n: int = 10) -> List[dict]:
    """Compute recommendations synchronously from the in-memory matrix.

    This is the fallback path used by /api/recommended when no precomputed
    row exists yet (e.g. immediately after the very first like).
    """
    if tfidf_matrix is None or tfidf_matrix.shape[0] == 0:
        return []

    liked_ids = [
        l.movie_id for l in db.query(Like).filter(Like.user_id == session_id).all()
    ]
    if not liked_ids:
        return []

    liked_indices = [
        movie_id_to_idx[movie_id]
        for movie_id in liked_ids
        if movie_id in movie_id_to_idx
    ]
    if not liked_indices:
        return []

    # Build a single user profile vector (centroid of liked-movie TF-IDF vectors).
    # Algebraically equivalent to averaging per-movie scores: mean_i(dot(v_i, q)) = dot(mean(v_i), q)
    profile = np.asarray(tfidf_matrix[liked_indices].mean(axis=0))  # (1, n_features) dense
    avg_scores = linear_kernel(profile, tfidf_matrix).ravel()       # (n_movies,) — one dot product

    # Top-k via O(n) partition + O(k log k) sort of candidates only.
    # Buffer by n_liked so liked-movie exclusions don't exhaust candidates.
    liked_set = set(liked_ids)
    n = len(avg_scores)
    k = min(top_n + len(liked_indices), n)
    if k >= n:
        ranked_indices = np.argsort(-avg_scores)
    else:
        top_k = np.argpartition(-avg_scores, k - 1)[:k]
        ranked_indices = top_k[np.argsort(-avg_scores[top_k])]

    recommendations = []

    for idx in ranked_indices:
        movie_id = movies_df.iloc[idx]["movie_id"]
        if movie_id in liked_set:
            continue
        row = movies_df.iloc[idx]
        recommendations.append(
            {
                "id": int(row["tmdb_id"]),
                "title": row["title"],
                "poster": TMDB_IMAGE_BASE + row["poster_path"]
                if row["poster_path"]
                else None,
            }
        )
        if len(recommendations) >= top_n:
            break
    return recommendations


@app.get("/api/recommended/stream")
async def stream_recommendations(
    db: Session = Depends(get_db),
    session_id: str = Depends(get_or_create_session_id),
):
    async def event_generator():
        try:
            yield f"data: {json.dumps({'progress': 5, 'message': 'Starting...'})}\n\n"
            await asyncio.sleep(0.06)

            if tfidf_matrix is None or tfidf_matrix.shape[0] == 0:
                yield f"data: {json.dumps({'progress': 100, 'message': 'No movie data available.', 'movies': []})}\n\n"
                return

            yield f"data: {json.dumps({'progress': 15, 'message': 'Fetching your liked movies...'})}\n\n"
            await asyncio.sleep(0.06)
            liked_ids = [l.movie_id for l in db.query(Like).filter(Like.user_id == session_id).all()]

            if not liked_ids:
                yield f"data: {json.dumps({'progress': 100, 'message': 'Like some movies to get recommendations!', 'movies': []})}\n\n"
                return

            yield f"data: {json.dumps({'progress': 30, 'message': 'Building your taste profile...'})}\n\n"
            await asyncio.sleep(0.08)
            liked_indices = [movie_id_to_idx[mid] for mid in liked_ids if mid in movie_id_to_idx]

            if not liked_indices:
                yield f"data: {json.dumps({'progress': 100, 'message': 'No vectorized movies found.', 'movies': []})}\n\n"
                return

            profile = np.asarray(tfidf_matrix[liked_indices].mean(axis=0))

            yield f"data: {json.dumps({'progress': 55, 'message': 'Scoring all movies...'})}\n\n"
            await asyncio.sleep(0.08)
            avg_scores = linear_kernel(profile, tfidf_matrix).ravel()

            yield f"data: {json.dumps({'progress': 75, 'message': 'Ranking recommendations...'})}\n\n"
            await asyncio.sleep(0.07)
            liked_set = set(liked_ids)
            n = len(avg_scores)
            k = min(10 + len(liked_indices), n)
            if k >= n:
                ranked_indices = np.argsort(-avg_scores)
            else:
                top_k = np.argpartition(-avg_scores, k - 1)[:k]
                ranked_indices = top_k[np.argsort(-avg_scores[top_k])]

            yield f"data: {json.dumps({'progress': 90, 'message': 'Assembling results...'})}\n\n"
            await asyncio.sleep(0.07)
            results = []
            for idx in ranked_indices:
                movie_id = int(movies_df.iloc[idx]["movie_id"])
                if movie_id in liked_set:
                    continue
                row = movies_df.iloc[idx]
                results.append({
                    "id": int(row["tmdb_id"]),
                    "title": row["title"],
                    "poster": TMDB_IMAGE_BASE + row["poster_path"] if row["poster_path"] else None,
                })
                if len(results) >= 10:
                    break

            yield f"data: {json.dumps({'progress': 100, 'message': 'Done!', 'movies': results})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'progress': -1, 'message': f'Error: {str(e)}', 'movies': []})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


def compute_and_store_recommendations(user_id: str) -> None:
    """Background task: compute top-10 recommendations for a user and persist them.

    Runs in a thread pool after the HTTP response is sent — never blocks a request.
    Opens its own DB session since the request session is closed by this point.
    """
    db = SessionLocal()
    try:
        if tfidf_matrix is None or tfidf_matrix.shape[0] == 0:
            return

        liked_ids = [
            l.movie_id for l in db.query(Like).filter(Like.user_id == user_id).all()
        ]

        if not liked_ids:
            # User has no likes — clear any existing precomputed row and stop.
            db.query(UserRecommendation).filter(UserRecommendation.user_id == user_id).delete()
            db.commit()
            return

        # Movies liked but not yet vectorized (added via TMDB after last global refresh)
        # are skipped gracefully — recommendations still computed from the rest.
        liked_indices = [
            movie_id_to_idx[mid] for mid in liked_ids if mid in movie_id_to_idx
        ]
        if not liked_indices:
            return

        # Build a single user profile vector (centroid of liked-movie TF-IDF vectors).
        # Algebraically equivalent to averaging per-movie scores: mean_i(dot(v_i, q)) = dot(mean(v_i), q)
        profile = np.asarray(tfidf_matrix[liked_indices].mean(axis=0))  # (1, n_features) dense
        avg_scores = linear_kernel(profile, tfidf_matrix).ravel()       # (n_movies,) — one dot product

        # Top-k via O(n) partition + O(k log k) sort of candidates only.
        # Buffer by n_liked so liked-movie exclusions don't exhaust candidates.
        liked_set = set(liked_ids)
        n = len(avg_scores)
        k = min(10 + len(liked_indices), n)
        if k >= n:
            ranked_indices = np.argsort(-avg_scores)
        else:
            top_k = np.argpartition(-avg_scores, k - 1)[:k]
            ranked_indices = top_k[np.argsort(-avg_scores[top_k])]

        results = []
        for idx in ranked_indices:
            movie_id = int(movies_df.iloc[idx]["movie_id"])
            if movie_id in liked_set:
                continue
            row = movies_df.iloc[idx]
            results.append(
                {
                    "id": int(row["tmdb_id"]),
                    "title": row["title"],
                    "poster": TMDB_IMAGE_BASE + row["poster_path"]
                    if row["poster_path"]
                    else None,
                }
            )
            if len(results) >= 10:
                break

        if pg_insert is not None:
            # Postgres: single atomic INSERT ... ON CONFLICT DO UPDATE.
            # Eliminates the race window — concurrent tasks serialize at the DB level.
            stmt = pg_insert(UserRecommendation).values(
                user_id=user_id,
                recommendations=results,
                computed_at=datetime.now(timezone.utc),
                vector_version=vector_version,
            )
            stmt = stmt.on_conflict_do_update(
                index_elements=["user_id"],
                set_={
                    "recommendations": stmt.excluded.recommendations,
                    "computed_at": stmt.excluded.computed_at,
                    "vector_version": stmt.excluded.vector_version,
                },
            )
            db.execute(stmt)
        else:
            # SQLite (local dev): single-process, no true parallelism — ORM path is safe.
            existing = db.get(UserRecommendation, user_id)
            if existing is None:
                db.add(UserRecommendation(
                    user_id=user_id,
                    recommendations=results,
                    computed_at=datetime.now(timezone.utc),
                    vector_version=vector_version,
                ))
            else:
                existing.recommendations = results
                existing.computed_at = datetime.now(timezone.utc)
                existing.vector_version = vector_version
        db.commit()
    finally:
        db.close()


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_movies_if_empty(db)
        load_vectors_into_cache(db)


@app.get("/api/search")
async def search_movies(query: str = Query(..., min_length=1)):
    url = f"{TMDB_BASE_URL}/search/movie?api_key={TMDB_API_KEY}&query={query}"
    response = requests.get(url)
    data = response.json().get("results", [])

    movies = []
    for m in data:
        poster_path = m.get("poster_path")
        poster_url = TMDB_IMAGE_BASE + poster_path if poster_path else None
        movies.append({"id": m["id"], "title": m["title"], "poster": poster_url})
    return movies


@app.post("/api/like")
async def like_movie(
    movie: dict = Body(...),
    db: Session = Depends(get_db),
    session_id: str = Depends(get_or_create_session_id),
):
    existing_movie: Optional[Movie] = (
        db.query(Movie).filter(Movie.tmdb_id == movie["id"]).first()
    )

    if not existing_movie:
        tmdb_data = requests.get(
            f"{TMDB_BASE_URL}/movie/{movie['id']}?api_key={TMDB_API_KEY}"
        ).json()
        poster_path = tmdb_data.get("poster_path") or fetch_poster_path(movie["id"])
        combined = combine_features(
            ", ".join([g["name"] for g in tmdb_data.get("genres", [])]),
            tmdb_data.get("overview", ""),
            "",  # cast not fetched here
            "",  # director not fetched here
        )
        existing_movie = Movie(
            tmdb_id=movie["id"],
            title=movie["title"],
            genres=", ".join([g["name"] for g in tmdb_data.get("genres", [])]),
            overview=tmdb_data.get("overview", ""),
            cast="",
            director="",
            poster_path=poster_path,
            combined_features=combined,
        )
        db.add(existing_movie)
        db.commit()
        db.refresh(existing_movie)

    like = Like(user_id=session_id, movie_id=existing_movie.id)
    try:
        db.add(like)
        db.commit()
    except IntegrityError:
        db.rollback()

    liked_movies = (
        db.query(Movie)
        .join(Like, Like.movie_id == Movie.id)
        .filter(Like.user_id == session_id)
        .all()
    )
    return {
        "message": "Movie liked!",
        "liked": [
            {
                "id": m.tmdb_id,
                "title": m.title,
                "poster": TMDB_IMAGE_BASE + m.poster_path if m.poster_path else None,
            }
            for m in liked_movies
        ],
    }


@app.post("/api/unlike")
async def unlike_movie(
    movie: dict = Body(...),
    db: Session = Depends(get_db),
    session_id: str = Depends(get_or_create_session_id),
):
    like = (
        db.query(Like)
        .join(Movie, Like.movie_id == Movie.id)
        .filter(Like.user_id == session_id, Movie.tmdb_id == movie["id"])
        .first()
    )
    if like:
        db.delete(like)
        db.commit()

    liked_movies = (
        db.query(Movie)
        .join(Like, Like.movie_id == Movie.id)
        .filter(Like.user_id == session_id)
        .all()
    )
    return {
        "message": "Movie unliked!",
        "liked": [
            {
                "id": m.tmdb_id,
                "title": m.title,
                "poster": TMDB_IMAGE_BASE + m.poster_path if m.poster_path else None,
            }
            for m in liked_movies
        ],
    }


@app.get("/api/liked")
async def get_liked_movies(
    db: Session = Depends(get_db),
    session_id: str = Depends(get_or_create_session_id),
):
    liked = (
        db.query(Movie)
        .join(Like, Like.movie_id == Movie.id)
        .filter(Like.user_id == session_id)
        .all()
    )
    return [
        {
            "id": m.tmdb_id,
            "title": m.title,
            "poster": TMDB_IMAGE_BASE + m.poster_path if m.poster_path else None,
        }
        for m in liked
    ]


@app.get("/api/recommended")
async def get_recommended_movies(
    db: Session = Depends(get_db),
    session_id: str = Depends(get_or_create_session_id),
):
    # Fast path: return precomputed results (written by background task after each like/unlike)
    rec = db.get(UserRecommendation, session_id)
    if rec is not None:
        return rec.recommendations

    # Fallback: no precomputed row yet (first visit, or background task still running)
    # Compute synchronously so the user always gets a response.
    return get_recommendations_live(db, session_id)


@app.get("/api/popular")
async def get_popular_movies(page: int = 1):
    url = f"{TMDB_BASE_URL}/movie/popular?api_key={TMDB_API_KEY}&page={page}"
    response = requests.get(url)
    data = response.json().get("results", [])

    movies = []
    for m in data:
        poster_path = m.get("poster_path")
        poster_url = TMDB_IMAGE_BASE + poster_path if poster_path else None
        movies.append({"id": m["id"], "title": m["title"], "poster": poster_url})
    return movies
