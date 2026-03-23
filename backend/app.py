import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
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
    from sqlalchemy.dialects.postgresql import JSONB
except Exception:  # pragma: no cover - fallback for SQLite
    from sqlalchemy import JSON as JSONB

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
# Recommendation model cache
# ---------------------------------------------------------------------------

vectorizer = TfidfVectorizer(stop_words="english")
tfidf_matrix = None
movies_df = pd.DataFrame()
movie_id_to_idx = {}
vector_version = 0
vectors_dirty = False  # set True on like/unlike; triggers lazy rebuild on /api/recommended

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


def refresh_vectors(db: Session):
    """Recompute TF-IDF vectors from DB and upsert movie_vectors rows."""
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


def get_recommendations(db: Session, session_id: str, top_n: int = 10) -> List[dict]:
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

    sim_scores = linear_kernel(tfidf_matrix[liked_indices], tfidf_matrix)
    avg_scores = np.asarray(sim_scores.mean(axis=0)).ravel()

    ranked_indices = np.argsort(-avg_scores)
    recommendations = []
    liked_set = set(liked_ids)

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


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_movies_if_empty(db)
        refresh_vectors(db)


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
    response: Response = None,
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

    global vectors_dirty
    vectors_dirty = True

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
        global vectors_dirty
        vectors_dirty = True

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
    global vectors_dirty
    if vectors_dirty or tfidf_matrix is None:
        refresh_vectors(db)
        vectors_dirty = False
    return get_recommendations(db, session_id)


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
