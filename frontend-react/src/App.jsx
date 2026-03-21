import { useState, useEffect } from "react";
import HomePage from "./pages/HomePage";
import LikedPage from "./pages/LikedPage";
import RecommendedPage from "./pages/RecommendedPage";
import { getLikedMovies } from "./api";

export default function App() {
  const [tab, setTab] = useState("home");
  const [likedMovies, setLikedMovies] = useState([]);
  const [likedLoading, setLikedLoading] = useState(true);

  const refreshLiked = async () => {
    const liked = await getLikedMovies();
    setLikedMovies(liked);
  };

  useEffect(() => {
    refreshLiked().finally(() => setLikedLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-gray-100 flex flex-col items-center">
      {/* Header */}
      <header className="bg-white shadow w-full p-4 flex flex-col items-center">
        <h1 className="text-3xl font-bold text-blue-600">
          🎬 Movie Recommendation Engine
        </h1>
        {/* Navigation */}
        <nav className="mt-4 flex space-x-4">
          <button
            onClick={() => setTab("home")}
            className={`px-4 py-2 rounded-lg font-medium transition ${
              tab === "home"
                ? "bg-blue-500 text-white shadow"
                : "bg-gray-200 hover:bg-gray-300"
            }`}
          >
            🏠 Home
          </button>
          <button
            onClick={() => setTab("liked")}
            className={`px-4 py-2 rounded-lg font-medium transition ${
              tab === "liked"
                ? "bg-pink-500 text-white shadow"
                : "bg-gray-200 hover:bg-gray-300"
            }`}
          >
            ❤️ Liked
          </button>
          <button
            onClick={() => setTab("recommended")}
            className={`px-4 py-2 rounded-lg font-medium transition ${
              tab === "recommended"
                ? "bg-yellow-400 text-white shadow"
                : "bg-gray-200 hover:bg-gray-300"
            }`}
          >
            ⭐ Recommended
          </button>
        </nav>
      </header>

      {/* Page Content */}
      <main className="w-full max-w-6xl p-6">
        {tab === "home" && <HomePage likedMovies={likedMovies} refreshLiked={refreshLiked} likedLoading={likedLoading} />}
        {tab === "liked" && <LikedPage likedMovies={likedMovies} refreshLiked={refreshLiked} likedLoading={likedLoading} />}
        {tab === "recommended" && <RecommendedPage />}
      </main>
    </div>
  );
}
