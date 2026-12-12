/*
 * Member home (M-01): whether ordering is open, search box, category
 * chips, producers and the most popular products this week.
 */
async function loadCategoryChips() {
  const data = await api.get("/api/categories");
  // Each chip is a link to the search page for that category
  document.getElementById("category-chips").innerHTML = data.categories
    .map((c) => `<a class="chip-button chip-link" href="/search?category=${c.id}">${escapeHtml(c.name)}</a>`)
    .join("");
}

async function loadHome() {
  try {
    const data = await api.get("/api/member/home");

    const status = document.getElementById("order-status");
    let text = data.ordering_open ? "Orders close Wednesday 23:59" : "Orders are closed. New week opens on Monday";
    if (data.demo_mode) text = "Demo mode: orders are open every day";
    document.getElementById("order-status-text").textContent = text;
    status.classList.toggle("status-line--closed", !data.ordering_open);
    status.hidden = false;

    document.getElementById("producer-list").innerHTML = data.producers.map((p) => member.producerCard(p)).join("");
    document.getElementById("popular-list").innerHTML = data.popular.map(member.productRow).join("");
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadCategoryChips().catch(() => {});
loadHome();
