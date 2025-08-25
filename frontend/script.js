const searchBox = document.getElementById("search-box");
const searchButton = document.getElementById("search-button");

async function searchMovies() {
    const query = searchBox.value.trim();
    if (!query) return;

    // Call your FastAPI backend
    const response = await fetch(`http://127.0.0.1:8000/api/search?query=${encodeURIComponent(query)}`);
    const movies = await response.json();

    // Display results below the search box
    let resultsDiv = document.getElementById("results");
    if (!resultsDiv) {
        resultsDiv = document.createElement("div");
        resultsDiv.id = "results";
        document.body.appendChild(resultsDiv);
    }

    resultsDiv.innerHTML = movies.map(m => `
        <div style="margin-bottom: 20px;">
            <h3>${m.title}</h3>
            ${m.poster ? `<img src="${m.poster}" width="150"/>` : ''}
            <br>
            <button onclick="likeMovie(${m.id}, '${m.title.replace(/'/g, "\\'")}', '${m.poster || ''}')">Like ❤️</button>
        </div>
    `).join('');
}

async function likeMovie(id, title, poster) {
    const response = await fetch("http://127.0.0.1:8000/api/like", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({id, title, poster})
    });
    const data = await response.json();
    console.log("Liked movies:", data.liked);
    showLikedMovies(data.liked);
}

function showLikedMovies(movies) {
    let likedDiv = document.getElementById("liked");
    if (!likedDiv) {
        likedDiv = document.createElement("div");
        likedDiv.id = "liked";
        likedDiv.innerHTML = "<h2>Liked Movies</h2>";
        document.body.appendChild(likedDiv);
    }

    likedDiv.innerHTML = "<h2>Liked Movies</h2>" + movies.map(m => `
        <div style="margin-bottom: 10px;">
            <strong>${m.title}</strong>
            ${m.poster ? `<img src="${m.poster}" width="100"/>` : ''}
        </div>
    `).join('');
}

// Trigger search when clicking button
searchButton.addEventListener("click", searchMovies);

// Trigger search when pressing Enter
searchBox.addEventListener("keyup", (event) => {
    if (event.key === "Enter") {
        searchMovies();
    }
});
