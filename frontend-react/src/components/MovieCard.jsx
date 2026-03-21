import { likeMovie, unlikeMovie, getLikedMovies } from "../api";
import { useEffect, useState } from "react";

export default function MovieCard({ movie }) {
  const [isLiked, setIsLiked] = useState(false);

  useEffect(() => {
    loadLikedStatus();
  }, []);

  const loadLikedStatus = async () => {
    const liked = await getLikedMovies();
    setIsLiked(liked.some(m => m.id === movie.id));
  };

  const toggleLike = async () => {
    if (isLiked) {
      await unlikeMovie(movie.id);
    } else {
      await likeMovie({
        id: movie.id,
        title: movie.title,
        poster: movie.poster_path
          ? `https://image.tmdb.org/t/p/w342${movie.poster_path}`
          : movie.poster || null,
      });
    }
    await loadLikedStatus();
  };

  return (
    <div style={{ textAlign: "center" }}>
      {movie.poster_path || movie.poster ? (
        <img
          src={`https://image.tmdb.org/t/p/w342${movie.poster_path || movie.poster}`}
          alt={movie.title}
          width="180"
        />
      ) : (
        <div style={{ width: "180px", height: "270px", backgroundColor: "#ccc" }} />
      )}
      <h4 style={{ fontSize: "14px" }}>{movie.title}</h4>
      <button
        onClick={toggleLike}
        style={{
          marginTop: "6px",
          padding: "4px 12px",
          borderRadius: "6px",
          border: "none",
          cursor: "pointer",
          backgroundColor: isLiked ? "#3b82f6" : "#e5e7eb",
          color: isLiked ? "white" : "black",
          fontWeight: "500",
        }}
      >
        {isLiked ? "❤️ Unlike" : "🤍 Like"}
      </button>
    </div>
  );
}
