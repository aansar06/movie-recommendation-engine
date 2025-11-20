import { useState, useEffect } from "react";
import { getLikedMovies, unlikeMovie } from "../api";

export default function Liked() {
  const [movies, setMovies] = useState([]);

  useEffect(() => {
    loadLiked();
  }, []);

  const loadLiked = async () => {
    const liked = await getLikedMovies();
    setMovies(liked);
  };

  const handleUnlike = async (id) => {
    await unlikeMovie(id);
    loadLiked();
  };

  return (
    <div>
      {movies.length === 0 && <p>No liked movies yet ❤️</p>}
      {movies.map((m) => (
        <div key={m.id} style={{ marginBottom: "20px" }}>
          <h3>{m.title}</h3>
          {m.poster && <img src={m.poster} width="150" alt={m.title} />}
          <button
            onClick={() => handleUnlike(m.id)}
            style={{ marginLeft: "10px", backgroundColor: "pink" }}
          >
            ❤️ Unlike
          </button>
        </div>
      ))}
    </div>
  );
}