const API_HOST = window.location.hostname || "localhost";
const BASE_URL = `http://${API_HOST}:8000/api`;
const fetchOpts = { credentials: "include" };

export async function searchMovies(query) {
  const res = await fetch(
    `${BASE_URL}/search?query=${encodeURIComponent(query)}`,
    fetchOpts
  );
  return res.json();
}

export async function likeMovie(movie) {
  const res = await fetch(`${BASE_URL}/like`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(movie),
    ...fetchOpts,
  });
  return res.json();
}

export async function unlikeMovie(id) {
  const res = await fetch(`${BASE_URL}/unlike`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id }),
    ...fetchOpts,
  });
  return res.json();
}

export async function getLikedMovies() {
  const res = await fetch(`${BASE_URL}/liked`, fetchOpts);
  return res.json();
}

export async function getRecommendedMovies() {
  const res = await fetch(`${BASE_URL}/recommended`, fetchOpts);
  return res.json();
}
