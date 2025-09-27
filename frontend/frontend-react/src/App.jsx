import { useState } from "react";
import Search from "./components/Search";
import Liked from "./components/Liked";
import Recommended from "./components/Recommended";

export default function App() {
  const [tab, setTab] = useState("search"); // "search" | "liked" | "recommended"

  return (
    <div style={{ padding: "20px", fontFamily: "Arial, sans-serif" }}>
      <h1>Movie Recommendation Engine</h1>
      <nav style={{ marginBottom: "20px" }}>
        <button onClick={() => setTab("search")}>🔍 Search</button>
        <button onClick={() => setTab("liked")}>❤️ Liked</button>
        <button onClick={() => setTab("recommended")}>⭐ Recommended</button>
      </nav>

      {tab === "search" && <Search />}
      {tab === "liked" && <Liked />}
      {tab === "recommended" && <Recommended />}
    </div>
  );
}
