const searchBox = document.getElementById("search-box");
const searchButton = document.getElementById("search-button");


// Search movies from backend
async function searchMovies() {
    const query = searchBox.value.trim();
    if (!query) return;

    const response = await fetch(`http://127.0.0.1:8000/api/search?query=${encodeURIComponent(query)}`);
    const movies = await response.json();

    let resultsDiv = document.getElementById("results");
    if (!resultsDiv) {
        resultsDiv = document.createElement("div");
        resultsDiv.id = "results";
        document.body.appendChild(resultsDiv);
    }

    // Render each movie with a Like/Unlike button
    resultsDiv.innerHTML = movies.map(m => `
        <div style="margin-bottom: 20px;">
            <h3>${m.title}</h3>
            ${m.poster ? `<img src="${m.poster}" width="150"/>` : ''}
            <button class="like-button" onclick="toggleLike(${m.id}, '${m.title}', '${m.poster || ''}', this)">
                ❤️ Like
            </button>
        </div>
    `).join('');

    // After rendering, update buttons if the movie is already liked
    updateLikeButtons();
}

// Toggle Like/Unlike
async function toggleLike(id, title, poster, btn) {
    const isLiked = btn.classList.contains("liked");

    if (!isLiked) {
        // Like the movie
        const response = await fetch("http://127.0.0.1:8000/api/like", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({id, title, poster})
        });
        const data = await response.json();
        btn.classList.add("liked");
        btn.textContent = "❤️ Liked";
    } else {
        // Unlike the movie
        const response = await fetch("http://127.0.0.1:8000/api/unlike", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({id})
        });
        const data = await response.json();
        btn.classList.remove("liked");
        btn.textContent = "❤️ Like";
    }
}



// Update Like buttons if movie is already liked
async function updateLikeButtons() {
    const response = await fetch("http://127.0.0.1:8000/api/liked");
    const likedMovies = await response.json();

    document.querySelectorAll(".like-button").forEach(btn => {
        const title = btn.parentElement.querySelector("h3").textContent;
        if (likedMovies.some(m => m.title === title)) {
            btn.classList.add("liked");
            btn.textContent = "❤️ Liked";
        } else {
            btn.classList.remove("liked");
            btn.textContent = "❤️ Like";
        }
    });
}

// Trigger search when clicking button or pressing Enter
searchButton.addEventListener("click", searchMovies);
searchBox.addEventListener("keyup", event => {
    if (event.key === "Enter") searchMovies();
});

// Tabs & sections
const likedTab = document.getElementById("liked-tab");
const recommendedTab = document.getElementById("Recommended-tab");

const searchSection = document.getElementById("search-section");
const likedSection = document.getElementById("liked-section");
const recommendedSection = document.getElementById("recommended-section");
const likedMoviesDiv = document.getElementById("liked-movies");

// Switch to Search tab
document.querySelectorAll(".search-tab").forEach(btn => {
    btn.addEventListener("click", () => {
        searchSection.classList.remove("hidden");
        likedSection.classList.add("hidden");
        recommendedSection.classList.add("hidden");
    });
});


// Switch to Liked tab
likedTab.addEventListener("click", async () => {
    searchSection.classList.add("hidden");
    recommendedSection.classList.add("hidden");
    likedSection.classList.remove("hidden");
    await loadLikedMovies();
});

recommendedTab.addEventListener("click", async () => {
    searchSection.classList.add("hidden");
    likedSection.classList.add("hidden");
    recommendedSection.classList.remove("hidden");
    await loadLikedMovies();
});

// Load liked movies
async function loadLikedMovies() {
    const response = await fetch("http://127.0.0.1:8000/api/liked");
    const movies = await response.json();

    likedMoviesDiv.innerHTML = movies.length
        ? movies.map(m => `
            <div style="margin-bottom: 20px;">
                <h3>${m.title}</h3>
                ${m.poster ? `<img src="${m.poster}" width="150"/>` : ""}
                <button class="like-button" onclick="toggleLike(${m.id}, '${m.title}', '${m.poster || ''}', this)">
                ❤️ Like
                </button>
            </div>
        `).join("")
        : "<p>No liked movies yet ❤️</p>";
        updateLikeButtons();
    
}

