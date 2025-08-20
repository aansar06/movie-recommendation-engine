from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os, requests

load_dotenv()
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"

app = FastAPI()

# Allow frontend to access API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/search")
async def search_movies(query: str = Query(..., min_length=1)):
    url = f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={query}"
    response = requests.get(url)
    data = response.json().get("results", [])

    movies = []
    for m in data:
        poster_url = TMDB_IMAGE_BASE + m["poster_path"] if m.get("poster_path") else None
        movies.append({
            "title": m["title"],
            "poster": poster_url
        })
    return movies
