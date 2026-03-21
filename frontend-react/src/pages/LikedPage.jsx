import { useAppStore } from "../store/AppContext";

export default function LikedPage() {
  const { likedMovies, likedLoaded, toggleLike } = useAppStore();

  if (!likedLoaded) return <p>Loading...</p>;

  return (
    <div>
      {likedMovies.length === 0 && <p>No liked movies yet ❤️</p>}
      {likedMovies.map((m) => (
        <div key={m.id} style={{ marginBottom: "20px" }}>
          <h3>{m.title}</h3>
          {m.poster && <img src={m.poster} width="150" alt={m.title} />}
          <button
            onClick={() => toggleLike(m)}
            style={{ marginLeft: "10px", backgroundColor: "pink" }}
          >
            ❤️ Unlike
          </button>
        </div>
      ))}
    </div>
  );
}
