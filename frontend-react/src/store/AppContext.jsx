import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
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
  const [recommendedProgress, setRecommendedProgress] = useState(0);
  const [recommendedProgressMessage, setRecommendedProgressMessage] = useState("");
  const esRef = useRef(null);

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
  // Opens an SSE stream to /api/recommended/stream and updates progress state
  // as events arrive. Closes the stream when progress reaches 100% or -1.
  const loadRecommended = useCallback(() => {
    // Guard: if a stream is already open, ignore duplicate calls (e.g. React StrictMode).
    // Tab unmount closes the stream via the cleanup effect, so re-mounts always start fresh.
    if (esRef.current) return;

    setRecommendedLoading(true);
    setRecommendedProgress(0);
    setRecommendedProgressMessage("Connecting...");

    const API_HOST = window.location.hostname || "localhost";
    const es = new EventSource(
      `http://${API_HOST}:8000/api/recommended/stream`,
      { withCredentials: true }
    );
    esRef.current = es;

    es.onmessage = async (event) => {
      const data = JSON.parse(event.data);
      setRecommendedProgress(data.progress);
      setRecommendedProgressMessage(data.message ?? "");

      if (data.progress === 100 || data.progress === -1) {
        es.close();
        esRef.current = null;

        const movies = data.movies ?? [];
        // Enrich movies that have no poster stored in the DB (same logic as before)
        const enriched = await Promise.all(
          movies.map(async (m) => {
            if (m.poster) return m;
            try {
              const res = await fetch(
                `https://api.themoviedb.org/3/movie/${m.id}?api_key=${TMDB_API_KEY}`
              );
              const tmdbData = await res.json();
              return {
                ...m,
                poster: tmdbData.poster_path
                  ? `${TMDB_IMAGE_BASE}${tmdbData.poster_path}`
                  : null,
              };
            } catch {
              return m;
            }
          })
        );

        setRecommendedMovies(enriched);
        setRecommendedLoaded(true);
        setRecommendedLoading(false);
      }
    };

    es.onerror = () => {
      es.close();
      esRef.current = null;
      setRecommendedLoading(false);
      setRecommendedProgressMessage("Failed to load recommendations.");
    };
  }, []);

  // Close any open SSE stream if the provider unmounts
  useEffect(() => {
    return () => {
      if (esRef.current) {
        esRef.current.close();
        esRef.current = null;
      }
    };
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
        recommendedProgress,
        recommendedProgressMessage,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export const useAppStore = () => useContext(AppContext);
