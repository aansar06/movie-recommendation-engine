import { useEffect } from "react";
import { useAppStore } from "../store/AppContext";

export default function RecommendedPage() {
  const { recommendedMovies, recommendedLoading, recommendedLoaded, loadRecommended } =
    useAppStore();

  useEffect(() => {
    if (!recommendedLoaded) loadRecommended();
  }, [recommendedLoaded, loadRecommended]);

  return (
    <div style={{ padding: "10px" }}>
      <h2 style={{ textAlign: "center", marginBottom: "20px" }}>
        ⭐ Top {recommendedMovies.length} Recommended Movies
      </h2>

      {recommendedLoading && (
        <p style={{ textAlign: "center" }}>Loading recommendations...</p>
      )}

      {!recommendedLoading && !recommendedLoaded && null}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fill, 200px)",
          gap: "20px",
          justifyContent: "center",
        }}
      >
        {recommendedMovies.map((m, index) => (
          <div
            key={m.id}
            style={{
              position: "relative",
              backgroundColor: "#f9f9f9",
              borderRadius: "10px",
              padding: "10px",
              boxShadow: "0px 2px 6px rgba(0,0,0,0.1)",
              textAlign: "center",
            }}
          >
            {/* 🔢 Ranking badge */}
            <div
              style={{
                position: "absolute",
                top: "10px",
                left: "10px",
                backgroundColor: "#ffcc00",
                borderRadius: "50%",
                width: "30px",
                height: "30px",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: "bold",
              }}
            >
              {index + 1}
            </div>

            {/* 🎥 Poster */}
            {m.poster ? (
              <img
                src={m.poster}
                alt={m.title}
                style={{
                  width: "100%",
                  borderRadius: "8px",
                  marginBottom: "10px",
                }}
              />
            ) : (
              <div
                style={{
                  width: "100%",
                  height: "300px",
                  backgroundColor: "#ddd",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  borderRadius: "8px",
                }}
              >
                🎬
              </div>
            )}

            {/* 🎭 Title */}
            <h4 style={{ margin: "0", fontSize: "16px" }}>{m.title}</h4>
          </div>
        ))}
      </div>

      {!recommendedLoading && recommendedLoaded && recommendedMovies.length === 0 && (
        <p style={{ textAlign: "center" }}>No recommended movies yet ⭐</p>
      )}
    </div>
  );
}
