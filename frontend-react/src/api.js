const BASE_URL = "http://127.0.0.1:8000/api";

export async function searchMovies(query) {
  const res = await fetch(`${BASE_URL}/search?query=${encodeURIComponent(query)}`);
  return res.json();
}

export async function likeMovie(movie) {
  const res = await fetch(`${BASE_URL}/like`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(movie),
  });
  return res.json();
}

export async function unlikeMovie(id) {
  const res = await fetch(`${BASE_URL}/unlike`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id }),
  });
  return res.json();
}

export async function getLikedMovies() {
  const res = await fetch(`${BASE_URL}/liked`);
  return res.json();
}

export async function getRecommendedMovies() {
  const res = await fetch(`${BASE_URL}/recommended`);
  return res.json();
}
