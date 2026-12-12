/*
 * My products (PR-02): the producer's products with price and stock,
 * each with an Edit button (FR-4).
 */
function productRow(p) {
  const stock = p.stock === 0
    ? `<span class="text-caption text-danger">Out of stock</span>`
    : `<span class="text-caption text-muted">${p.stock} ${ui.unitLabel(p.unit, p.stock)} in stock</span>`;
  return `
    <li class="card card--row">
      ${ui.photo(p.category, "", p.photo_url)}
      <span class="stack stack--tight card__grow">
        <span class="text-label">${escapeHtml(p.name)}</span>
        <span class="text-title">${ui.money(p.price_cents)} / ${ui.unitLabel(p.unit, 1)}</span>
        ${stock}
      </span>
      <a class="btn btn--secondary btn--small" href="/producer/products/${p.id}/edit">
        Edit<span class="visually-hidden"> ${escapeHtml(p.name)}</span>
      </a>
    </li>`;
}

async function loadProducts() {
  try {
    const data = await api.get("/api/producer/products");
    document.getElementById("product-list").innerHTML = data.products.map(productRow).join("");
    document.getElementById("empty").hidden = data.products.length > 0;
    document.getElementById("closed-notice").hidden = data.publishing_open;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadProducts();
