import { likeMovie, unlikeMovie } from "../api";

export default function MovieCard({ movie, likedMovies, refreshLiked }) {
  const isLiked = likedMovies ? likedMovies.some((m) => m.id === movie.id) : false;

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
    await refreshLiked();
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
