from fastapi import FastAPI, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os, requests
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel
import numpy as np

load_dotenv()
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342"
TMDB_BASE_URL = "https://api.themoviedb.org/3"

app = FastAPI()

# Allow frontend to access API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
liked_movies = []

GENRE_WEIGHT = 5 # weight for genre matches

# combining features for content-based filtering 
def combine_features(row):
    return (
        str(row['genres']) + " " +
        str(row['overview']) + " " +
        str(row['cast']) + " " +
        str(row['director'])
    )

df = pd.read_csv("tmdb_metadata.csv")
vectorizer = TfidfVectorizer(stop_words="english")
df["combined_features"] = df.apply(combine_features, axis=1)
tfidf_matrix = vectorizer.fit_transform(df["combined_features"].fillna(""))
cosine_sim = linear_kernel(tfidf_matrix, tfidf_matrix)
indices = pd.Series(df.index, index=df["title"]).drop_duplicates()

def fetch_poster(tmbdid):
    url = f"{TMDB_BASE_URL}/movie/{tmbdid}?api_key={TMDB_API_KEY}"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        if data.get("poster_path"):
            return TMDB_IMAGE_BASE + data["poster_path"]
    return None

def get_recommendations(liked_movies, top_n=10):
    if not liked_movies:
        return []

    liked_titles = {m["title"] for m in liked_movies}
    sim_scores_list = []

    # Collect similarity rows for each liked movie
    for movie in liked_movies:
        title = movie.get("title")
        if title not in indices:
            continue  # skip if movie not in dataset
        idx = indices[title]
        sim_scores_list.append(cosine_sim[idx])

    if not sim_scores_list:
        return []

    # Stack all similarity vectors and compute element-wise average
    avg_scores = np.mean(np.vstack(sim_scores_list), axis=0)

    # Get indices sorted by similarity score in descending order
    sim_indices = np.argsort(-avg_scores)

    # Filter out already liked movies
    movie_indices = [i for i in sim_indices if df["title"].iloc[i] not in liked_titles]

    # Prepare final recommendations
    recommendations = []
    for i in movie_indices[:top_n]:
        movie_data = df.iloc[i]
        tmdbId = int(movie_data["tmdbId"])
        poster_url = fetch_poster(tmdbId)
        recommendations.append({
            "id": tmdbId,
            "title": movie_data["title"],
            "poster": poster_url
        })
    return recommendations




@app.get("/api/search")
async def search_movies(query: str = Query(..., min_length=1)):
    url = f"https://api.themoviedb.org/3/search/movie?api_key={TMDB_API_KEY}&query={query}"
    response = requests.get(url)
    data = response.json().get("results", [])

    movies = []
    for m in data:
        poster_url = TMDB_IMAGE_BASE + m["poster_path"] if m.get("poster_path") else None
        movies.append({
            "id": m["id"],
            "title": m["title"],
            "poster": poster_url
        })
    return movies

@app.post("/api/like")
async def like_movie(movie: dict = Body(...)):
    global df, tfidf_matrix, cosine_sim, indices

    # avoid duplicates
    if not any(m["id"] == movie["id"] for m in liked_movies):
        liked_movies.append(movie)

        # dynamically add movie to dataframe if missing
        if movie["title"] not in indices:
            tmdb_data = requests.get(f"{TMDB_BASE_URL}/movie/{movie['id']}?api_key={TMDB_API_KEY}").json()
            new_row = {
                "tmdbId": movie["id"],
                "title": movie["title"],
                "genres": ", ".join([g["name"] for g in tmdb_data.get("genres", [])]),
                "overview": tmdb_data.get("overview", ""),
                
            }
            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            df["combined_features"] = df.apply(combine_features, axis=1)

            # Recompute TF-IDF & cosine similarity
            tfidf_matrix = vectorizer.fit_transform(df["combined_features"].fillna(""))
            cosine_sim = linear_kernel(tfidf_matrix, tfidf_matrix)
            indices = pd.Series(df.index, index=df["title"]).drop_duplicates()

    return {"message": "Movie liked!", "liked": liked_movies}


@app.post("/api/unlike")
async def unlike_movie(movie: dict = Body(...)):
    global liked_movies
    # Remove the movie with the given id from liked_movies
    liked_movies = [m for m in liked_movies if m["id"] != movie["id"]]

    # run ml model to get content-based recommendations
    #if len(liked_movies) > 0:
        #get_recommendations(liked_movies)
    return {"message": "Movie unliked!", "liked": liked_movies}


@app.get("/api/liked")
async def get_liked_movies():
    return liked_movies

@app.get("/api/recommended")
async def get_recommended_movies():
    return get_recommendations(liked_movies)

@app.get("/api/popular")
async def get_popular_movies(page: int = 1):
    url = f"{TMDB_BASE_URL}/movie/popular?api_key={TMDB_API_KEY}&page={page}"
    response = requests.get(url)
    data = response.json().get("results", [])

    movies = []
    for m in data:
        poster_url = TMDB_IMAGE_BASE + m["poster_path"] if m.get("poster_path") else None
        movies.append({
            "id": m["id"],
            "title": m["title"],
            "poster": poster_url
        })
    return movies
