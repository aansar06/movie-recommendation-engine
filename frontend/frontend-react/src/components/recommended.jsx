import { useState, useEffect } from "react";
import { getRecommendedMovies } from "../api";

export default function Recommended() {
  const [movies, setMovies] = useState([]);

  useEffect(() => {
    loadRecommended();
  }, []);

  const loadRecommended = async () => {
    const recommended = await getRecommendedMovies();
    setMovies(recommended);
  };

  return (
    <div>
      {movies.length === 0 && <p>No recommended movies yet ⭐</p>}
      {movies.map((m) => (
        <div key={m.id} style={{ marginBottom: "20px" }}>
          <h3>{m.title}</h3>
          {m.poster && <img src={m.poster} width="150" alt={m.title} />}
        </div>
      ))}
    </div>
  );
}
