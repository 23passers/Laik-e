/*
 * Search (M-02, FR-9): search producers AND products by name or category.
 * The search words and the category are kept in the address
 * (/search?q=tomato&category=1), so the browser's Back button and links
 * from the home page work.
 */
const searchForm = document.getElementById("search-form");
const results = document.getElementById("results");
const resultCount = document.getElementById("result-count");
const params = new URLSearchParams(window.location.search);

let selectedCategory = params.get("category") || "";
let lastData = null;
searchForm.q.value = params.get("q") || "";
if (params.get("show") === "producers") searchForm.show.value = "producers";

async function loadChips() {
  const data = await api.get("/api/categories");
  const chips = [{ id: "", name: "All" }, ...data.categories];
  document.getElementById("category-chips").innerHTML = chips.map((c) =>
    `<button class="chip-button" type="button" data-category="${c.id}"
       aria-pressed="${String(c.id) === selectedCategory}">${escapeHtml(c.name)}</button>`).join("");
}

function showResults() {
  if (!lastData) return;
  const show = searchForm.show.value;
  const list = show === "products" ? lastData.products : lastData.producers;
  results.innerHTML = show === "products"
    ? list.map(member.productRow).join("")
    : list.map((p) => member.producerCard(p)).join("");

  const words = searchForm.q.value.trim();
  const n = list.length;
  const what = show === "products" ? "product" : "producer";
  resultCount.textContent = `${n} ${what}${n === 1 ? "" : "s"}${words ? ` for “${words}”` : ""}`;
}

async function runSearch() {
  const q = searchForm.q.value.trim();
  const query = new URLSearchParams();
  if (q) query.set("q", q);
  if (selectedCategory) query.set("category", selectedCategory);
  if (searchForm.show.value === "producers") query.set("show", "producers");
  // Update the address without reloading the page
  history.replaceState(null, "", `/search${query.toString() ? "?" + query : ""}`);

  try {
    lastData = await api.get(`/api/member/search?${query}`);
    document.getElementById("load-error").hidden = true;
    showResults();
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

// Search while typing, after a 250 ms pause (NFR-2: fewer requests)
let timer;
searchForm.q.addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(runSearch, 250);
});

// Category chips: one selected at a time
document.getElementById("category-chips").addEventListener("click", (event) => {
  const chip = event.target.closest(".chip-button");
  if (!chip) return;
  selectedCategory = chip.dataset.category;
  document.querySelectorAll("#category-chips .chip-button")
    .forEach((c) => c.setAttribute("aria-pressed", String(c === chip)));
  runSearch();
});

// Products / Producers switch: no new request needed, the data is already here
searchForm.querySelectorAll("input[name=show]").forEach((radio) => {
  radio.addEventListener("change", () => { showResults(); runSearch(); });
});

loadChips().catch(() => {});
runSearch();
