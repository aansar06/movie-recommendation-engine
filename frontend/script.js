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
