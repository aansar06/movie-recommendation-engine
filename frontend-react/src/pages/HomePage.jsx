import { useEffect, useState } from "react";
import MovieCard from "../components/MovieCard";

export default function HomePage({ likedMovies, refreshLiked }) {
  const [movies, setMovies] = useState([]);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState(""); // search input

  useEffect(() => {
    loadMovies(1, query); // initial load
    // infinite scroll listener
    const handleScroll = () => {
      if (
        window.innerHeight + window.scrollY >=
          document.body.offsetHeight - 500 &&
        !loading
      ) {
        setPage((prev) => prev + 1);
      }
    };
    window.addEventListener("scroll", handleScroll);
    return () => window.removeEventListener("scroll", handleScroll);
  }, [query]);

  useEffect(() => {
    if (page > 1) loadMovies(page, query);
  }, [page]);

  const loadMovies = async (pageNum, searchQuery) => {
    setLoading(true);
    let url = "";

    if (searchQuery) {
      url = `https://api.themoviedb.org/3/search/movie?api_key=${
        import.meta.env.VITE_TMDB_API_KEY
      }&query=${encodeURIComponent(searchQuery)}&page=${pageNum}`;
    } else {
      url = `https://api.themoviedb.org/3/movie/popular?api_key=${
        import.meta.env.VITE_TMDB_API_KEY
      }&page=${pageNum}`;
    }

    const res = await fetch(url);
    const data = await res.json();

    // if pageNum = 1, reset movies (so new search clears old results)
    setMovies((prev) =>
      pageNum === 1 ? data.results : [...prev, ...data.results]
    );

    setLoading(false);
  };

  const handleSearch = () => {
    setPage(1);
    loadMovies(1, query);
  };

  return (
    <div style={{ padding: "10px" }}>
      {/* 🔍 Search Bar */}
      <div style={{ marginBottom: "20px", textAlign: "center" }}>
        <input
          type="text"
          value={query}
          placeholder="Search for a movie..."
          onChange={(e) => setQuery(e.target.value)}
          onKeyUp={(e) => e.key === "Enter" && handleSearch()}
          style={{ padding: "5px", width: "250px", marginRight: "10px" }}
        />
        <button onClick={handleSearch}>Search</button>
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
        {movies.map((movie) => (
          <MovieCard key={movie.id} movie={movie} likedMovies={likedMovies} refreshLiked={refreshLiked} />
        ))}
      </div>

      {loading && <p style={{ textAlign: "center" }}>Loading more movies...</p>}
    </div>
  );
}
