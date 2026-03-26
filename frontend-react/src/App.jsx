import { useState } from "react";
import { AppProvider } from "./store/AppContext";
import HomePage from "./pages/HomePage";
import LikedPage from "./pages/LikedPage";
import RecommendedPage from "./pages/RecommendedPage";

export default function App() {
  const [tab, setTab] = useState("home");

  return (
    <AppProvider>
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
              ❤️ Your Liked Movies
            </button>
            <button
              onClick={() => setTab("recommended")}
              className={`px-4 py-2 rounded-lg font-medium transition ${
                tab === "recommended"
                  ? "bg-yellow-400 text-white shadow"
                  : "bg-gray-200 hover:bg-gray-300"
              }`}
            >
              ⭐ Generate Recommendations
            </button>
          </nav>
        </header>

        {/* Page Content */}
        <main className="w-full max-w-6xl p-6">
          {tab === "home" && <HomePage />}
          {tab === "liked" && <LikedPage />}
          {tab === "recommended" && <RecommendedPage />}
        </main>
      </div>
    </AppProvider>
  );
}
