from fastapi import FastAPI, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os, requests
import pandas as pd
#from sklearn.feature_extraction.text import TfidfVectorizer
#from sklearn.metrics.pairwise import linear_kernel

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
liked_movies = []
"""
# combining features for content-based filtering 
def combine_features(row):
    return (
        str(row['genres']) + " " +
        str(row['keywords']) + " " +
        str(row['overview']) + " " +
        str(row['cast']) + " " +
        str(row['crew'])
    )

df = pd.read_csv("tmdb_metadata.csv")
vectorizer = TfidfVectorizer(stop_words="english")
tfidf_matrix = vectorizer.fit_transform(df["combined_features"].fillna(""))
cosine_sim = linear_kernel(tfidf_matrix, tfidf_matrix)
indices = pd.Series(df.index, index=df["title"]).drop_duplicates()


def get_recommendations(liked_movies, top_n=10):
    sim_scores = []
    for movie in liked_movies:
        idx = indices[movie["title"]]
        sim_scores.append(cosine_sim[idx])
    avg_scores = sum(sim_scores) / len(sim_scores)

    sim_scores = list(enumerate(avg_scores))
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
    sim_scores = sim_scores[:top_n+len(liked_movies)]
    movie_indices = [i[0] for i in sim_scores if df["title"].iloc[i[0]] not in liked_movies]
    return df["title"].iloc[movie_indices][:top_n]
"""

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
    # avoid duplicates
    if not any(m["id"] == movie["id"] for m in liked_movies):
        liked_movies.append(movie)
    
    # run ml model to get content-based recommendations
    #get_recommendations(liked_movies)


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
