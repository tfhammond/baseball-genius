const searchBox = document.getElementById("search-box");
const statusBox = document.getElementById("search-status");
const resultsBox = document.getElementById("search-results");
const selectedPanel = document.getElementById("selected-subject");
const selectedKind = document.getElementById("selected-kind");
const selectedName = document.getElementById("selected-name");
const clearSelectionBtn = document.getElementById("clear-selection");

// Fetch itself rejected: the request never got a response.
const NETWORK_FAILED = "Search could not be completed. Check your connection and try again.";
// A response came back but was not OK and had no message of its own, or was not JSON.
const SERVER_FAILED = "Search could not be completed because the server returned an error. Try again in a moment.";
const TRUNCATED = "More players or teams match. Type more of the name to narrow the list.";
const SELECTED_LABELS = { player: "Selected player:", team: "Selected team:" };

let debounceTimer = null;
let controller = null;

function clearResults() {
  resultsBox.replaceChildren();
}

function showMessage(message, cssClass = "") {
  statusBox.className = `search-status ${cssClass}`.trim();
  statusBox.textContent = message;
}

/**
 * The years a subject appears in the data, shown only to tell apart two results with the same name.
 * Either year can be null in the API response; a missing year is never shown as a number.
 */
function yearRange(item) {
  const first = item.first_year;
  const last = item.last_year;
  if (first != null && last != null) {
    return first === last ? `${first}` : `${first}-${last}`;
  }
  if (first != null) return `${first}, last year unavailable`;
  if (last != null) return `first year unavailable, ${last}`;
  return "years unavailable";
}

function buildGroup(title, items) {
  const section = document.createElement("section");
  section.className = "result-group";

  const heading = document.createElement("h2");
  heading.textContent = title;
  section.appendChild(heading);

  const ul = document.createElement("ul");
  items.forEach(item => {
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "search-result-item";
    const name = item.name || item.id;
    const years = item.shares_name ? yearRange(item) : "";
    button.dataset.kind = item.kind;
    button.dataset.id = item.id;
    // A team id is not unique (WAS is two clubs), so a team is keyed on id plus franchise_id.
    button.dataset.franchiseId = item.franchise_id ?? "";
    button.dataset.name = name;
    button.dataset.label = years ? `${name} (${years})` : name;
    button.textContent = name;
    if (years) {
      const span = document.createElement("span");
      span.className = "result-years";
      span.textContent = ` (${years})`;
      button.appendChild(span);
    }
    li.appendChild(button);
    ul.appendChild(li);
  });

  section.appendChild(ul);
  return section;
}

function renderResults(results) {
  clearResults();

  const players = results.filter(r => r.kind === "player");
  const teams = results.filter(r => r.kind === "team");

  if (players.length > 0) {
    resultsBox.appendChild(buildGroup("Player results", players));
  }
  if (teams.length > 0) {
    resultsBox.appendChild(buildGroup("Team results", teams));
  }
}

async function performSearch(query) {
  if (controller) {
    controller.abort();
    controller = null;
  }

  // Count code points, as the server does, so an emoji is one character.
  if ([...query].length < 2) {
    clearResults();
    showMessage("");
    return;
  }

  controller = new AbortController();
  showMessage("Searching...", "search-loading");

  let response;
  try {
    response = await fetch(
      `/api/search/?q=${encodeURIComponent(query)}`,
      {
        credentials: "same-origin",
        signal: controller.signal
      }
    );
  } catch (error) {
    if (error.name === "AbortError") {
      return;
    }
    clearResults();
    showMessage(NETWORK_FAILED, "search-error");
    return;
  }

  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    if (error.name === "AbortError") {
      return;
    }
    data = null;
  }

  if (!data || typeof data !== "object" || !data.status) {
    clearResults();
    showMessage(SERVER_FAILED, "search-error");
    return;
  }

  if (data.status === "ok" && response.ok) {
    const results = Array.isArray(data.results) ? data.results : [];
    if (results.length === 0) {
      clearResults();
      showMessage(`No players or teams match "${query}".`, "search-empty");
      return;
    }
    renderResults(results);
    showMessage(data.truncated ? TRUNCATED : "");
    return;
  }

  clearResults();
  showMessage(data.message || SERVER_FAILED, "search-error");
}

if (searchBox) {
  searchBox.addEventListener("input", event => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => {
      performSearch(event.target.value.trim());
    }, 250);
  });
}

if (resultsBox) {
  resultsBox.addEventListener("click", event => {
    const itemBtn = event.target.closest(".search-result-item");
    if (!itemBtn) return;

    const { kind, id, franchiseId, name, label } = itemBtn.dataset;
    searchBox.value = name;
    clearResults();
    showMessage("");

    if (selectedPanel && selectedKind && selectedName) {
      selectedKind.textContent = SELECTED_LABELS[kind] ?? "";
      selectedName.textContent = label;
      selectedPanel.dataset.selectedKind = kind;
      selectedPanel.dataset.selectedId = id;
      selectedPanel.dataset.selectedFranchiseId = franchiseId;
      selectedPanel.hidden = false;
    }
  });
}

if (clearSelectionBtn && selectedPanel) {
  clearSelectionBtn.addEventListener("click", () => {
    selectedPanel.hidden = true;
    delete selectedPanel.dataset.selectedKind;
    delete selectedPanel.dataset.selectedId;
    delete selectedPanel.dataset.selectedFranchiseId;
    searchBox.value = "";
    searchBox.focus();
  });
}
