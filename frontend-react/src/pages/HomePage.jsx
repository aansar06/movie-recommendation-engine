import { useEffect, useRef } from "react";
import { useAppStore } from "../store/AppContext";
import MovieCard from "../components/MovieCard";

export default function HomePage() {
  const {
    homeMovies,
    homePage,
    homeQuery,
    setHomeQuery,
    homeLoading,
    homeLoadedForQuery,
    loadHomeMovies,
  } = useAppStore();

  // Refs so the scroll handler always sees the latest values without
  // needing to be re-registered on every state change.
  const loadingRef = useRef(homeLoading);
  const pageRef = useRef(homePage);
  const queryRef = useRef(homeQuery);

  useEffect(() => { loadingRef.current = homeLoading; }, [homeLoading]);
  useEffect(() => { pageRef.current = homePage; }, [homePage]);
  useEffect(() => { queryRef.current = homeQuery; }, [homeQuery]);

  // Fetch when the query changes or when switching back to this tab
  // and results for the current query haven't been loaded yet.
  useEffect(() => {
    if (homeLoadedForQuery !== homeQuery) {
      loadHomeMovies(1, homeQuery);
    }

    const handleScroll = () => {
      if (
        window.innerHeight + window.scrollY >= document.body.offsetHeight - 500 &&
        !loadingRef.current
      ) {
        loadHomeMovies(pageRef.current + 1, queryRef.current);
      }
    };

    window.addEventListener("scroll", handleScroll);
    return () => window.removeEventListener("scroll", handleScroll);
  }, [homeQuery, homeLoadedForQuery, loadHomeMovies]);

  return (
    <div style={{ padding: "10px" }}>
      {/* 🔍 Search Bar */}
      <div style={{ marginBottom: "20px", textAlign: "center" }}>
        <input
          type="text"
          value={homeQuery}
          placeholder="Search for a movie..."
          onChange={(e) => setHomeQuery(e.target.value)}
          onKeyUp={(e) => e.key === "Enter" && loadHomeMovies(1, homeQuery)}
          style={{ padding: "5px", width: "250px", marginRight: "10px" }}
        />
        <button onClick={() => loadHomeMovies(1, homeQuery)}>Search</button>
      </div>

      {/* 🎥 Movie Grid */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, 200px)",
          gap: "20px",
          justifyContent: "center",
        }}
      >
        {homeMovies.map((movie) => (
          <MovieCard key={movie.id} movie={movie} />
        ))}
      </div>

      {homeLoading && <p style={{ textAlign: "center" }}>Loading more movies...</p>}
    </div>
  );
}
