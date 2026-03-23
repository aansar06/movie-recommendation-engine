import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { getLikedMovies, likeMovie, unlikeMovie, getRecommendedMovies } from "../api";

const TMDB_API_KEY = import.meta.env.VITE_TMDB_API_KEY;
const TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p/w342";

const AppContext = createContext(null);

export function AppProvider({ children }) {
  // ── Liked ──────────────────────────────────────────────────────────────
  const [likedMovies, setLikedMovies] = useState([]);
  const [likedIds, setLikedIds] = useState(new Set()); // O(1) lookup
  const [likedLoaded, setLikedLoaded] = useState(false);

  // ── Home ───────────────────────────────────────────────────────────────
  const [homeMovies, setHomeMovies] = useState([]);
  const [homePage, setHomePage] = useState(1);
  const [homeQuery, setHomeQuery] = useState("");
  // tracks which query's results are currently in homeMovies — null = nothing loaded yet
  const [homeLoadedForQuery, setHomeLoadedForQuery] = useState(null);
  const [homeLoading, setHomeLoading] = useState(false);

  // ── Recommended ────────────────────────────────────────────────────────
  const [recommendedMovies, setRecommendedMovies] = useState([]);
  const [recommendedLoading, setRecommendedLoading] = useState(false);
  const [recommendedLoaded, setRecommendedLoaded] = useState(false);

  // Fetch liked once on app start
  useEffect(() => {
    (async () => {
      const liked = await getLikedMovies();
      setLikedMovies(liked);
      setLikedIds(new Set(liked.map((m) => m.id)));
      setLikedLoaded(true);
    })();
  }, []);

  // ── toggleLike — optimistic update with rollback ───────────────────────
  const toggleLike = useCallback(
    async (movie) => {
      const wasLiked = likedIds.has(movie.id);
      const movieEntry = {
        id: movie.id,
        title: movie.title,
        // handle both TMDB movies (poster_path) and already-liked entries (poster)
        poster: movie.poster_path
          ? `${TMDB_IMAGE_BASE}${movie.poster_path}`
          : movie.poster || null,
      };

      // Apply immediately — no waiting for the network
      if (wasLiked) {
        setLikedIds((s) => { const n = new Set(s); n.delete(movie.id); return n; });
        setLikedMovies((prev) => prev.filter((m) => m.id !== movie.id));
      } else {
        setLikedIds((s) => new Set([...s, movie.id]));
        setLikedMovies((prev) => [...prev, movieEntry]);
      }

      // Recommendations are now stale — re-fetch next time Recommended is opened
      setRecommendedLoaded(false);

      try {
        if (wasLiked) {
          await unlikeMovie(movie.id);
        } else {
          await likeMovie(movieEntry);
        }
      } catch {
        // Network failed — undo the optimistic change
        if (wasLiked) {
          setLikedIds((s) => new Set([...s, movie.id]));
          setLikedMovies((prev) => [...prev, movieEntry]);
        } else {
          setLikedIds((s) => { const n = new Set(s); n.delete(movie.id); return n; });
          setLikedMovies((prev) => prev.filter((m) => m.id !== movie.id));
        }
        setRecommendedLoaded(true); // nothing changed, don't force a re-fetch
      }
    },
    [likedIds]
  );

  // ── loadHomeMovies ─────────────────────────────────────────────────────
  // Stable reference (only uses state setters, not state values).
  const loadHomeMovies = useCallback(async (pageNum, query) => {
    setHomeLoading(true);
    const url = query
      ? `https://api.themoviedb.org/3/search/movie?api_key=${TMDB_API_KEY}&query=${encodeURIComponent(query)}&page=${pageNum}`
      : `https://api.themoviedb.org/3/movie/popular?api_key=${TMDB_API_KEY}&page=${pageNum}`;
    const res = await fetch(url);
    const data = await res.json();
    setHomeMovies((prev) => (pageNum === 1 ? data.results : [...prev, ...data.results]));
    setHomePage(pageNum);
    setHomeLoadedForQuery(query); // marks this query as "done"
    setHomeLoading(false);
  }, []);

  // ── loadRecommended ────────────────────────────────────────────────────
  // Stable reference — callers check recommendedLoaded before calling.
  const loadRecommended = useCallback(async () => {
    setRecommendedLoading(true);
    const movies = await getRecommendedMovies();

    // Enrich movies that have no poster stored in the DB
    const enriched = await Promise.all(
      movies.map(async (m) => {
        if (m.poster) return m;
        try {
          const res = await fetch(
            `https://api.themoviedb.org/3/movie/${m.id}?api_key=${TMDB_API_KEY}`
          );
          const data = await res.json();
          return {
            ...m,
            poster: data.poster_path
              ? `${TMDB_IMAGE_BASE}${data.poster_path}`
              : null,
          };
        } catch {
          return m; // leave poster null on failure, don't break the whole list
        }
      })
    );

    setRecommendedMovies(enriched);
    setRecommendedLoaded(true);
    setRecommendedLoading(false);
  }, []);

  return (
    <AppContext.Provider
      value={{
        // liked
        likedMovies,
        likedIds,
        likedLoaded,
        toggleLike,
        // home
        homeMovies,
        homePage,
        homeQuery,
        setHomeQuery,
        homeLoading,
        homeLoadedForQuery,
        loadHomeMovies,
        // recommended
        recommendedMovies,
        recommendedLoading,
        recommendedLoaded,
        loadRecommended,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export const useAppStore = () => useContext(AppContext);
