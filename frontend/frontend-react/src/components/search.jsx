import { useState, useEffect } from "react";
import { searchMovies, likeMovie, unlikeMovie, getLikedMovies } from "../api";

export default function Search() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [likedMovies, setLikedMovies] = useState([]);

  useEffect(() => {
    loadLiked();
  }, []);

  const loadLiked = async () => {
    const liked = await getLikedMovies();
    setLikedMovies(liked);
  };

  const handleSearch = async () => {
    if (!query) return;
    const movies = await searchMovies(query);
    setResults(movies);
  };

  const toggleLike = async (movie) => {
    const isLiked = likedMovies.some((m) => m.id === movie.id);
    if (isLiked) {
      await unlikeMovie(movie.id);
    } else {
      await likeMovie(movie);
    }
    loadLiked();
  };

  return (
    <div>
      <input
        type="text"
        value={query}
        placeholder="Search for a movie..."
        onChange={(e) => setQuery(e.target.value)}
        onKeyUp={(e) => e.key === "Enter" && handleSearch()}
        style={{ padding: "5px", width: "250px", marginRight: "10px" }}
      />
      <button onClick={handleSearch}>Search</button>

      <div style={{ marginTop: "20px" }}>
        {results.map((m) => {
          const isLiked = likedMovies.some((lm) => lm.id === m.id);
          return (
            <div key={m.id} style={{ marginBottom: "20px" }}>
              <h3>{m.title}</h3>
              {m.poster && <img src={m.poster} width="150" alt={m.title} />}
              <button
                onClick={() => toggleLike(m)}
                style={{
                  marginLeft: "10px",
                  backgroundColor: isLiked ? "pink" : "white",
                }}
              >
                {isLiked ? "❤️ Unlike" : "❤️ Like"}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
