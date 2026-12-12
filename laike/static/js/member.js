/*
 * member.js – pieces shared by the member pages (home, search, producer
 * page, map): drawing producer and product cards, the favourite heart
 * (FR-14) and the "Add to basket" buttons (FR-11).
 */
const ICONS = "/static/img/icons.svg";

const member = {
  icon(name, extraClass = "") {
    return `<svg class="icon ${extraClass}" aria-hidden="true"><use href="${ICONS}#${name}"></use></svg>`;
  },

  // "★ 4.7 · 3 reviews" (or "No reviews yet")
  rating(p, withCount = false) {
    if (!p.review_count) return `<span class="text-caption text-muted">No reviews yet</span>`;
    const count = withCount ? ` · ${p.review_count} review${p.review_count === 1 ? "" : "s"}` : "";
    return `<span class="rating">${member.icon("star", "icon--sm icon--star")}
              <span>${p.rating}${count}</span>
              <span class="visually-hidden"> out of 5</span></span>`;
  },

  // Heart button. aria-pressed tells screen readers if it is "on".
  heart(p) {
    const label = p.is_favourite ? "Remove from favourites" : "Add to favourites";
    return `<button class="heart-button js-favourite" type="button"
              data-producer-id="${p.id}" aria-pressed="${p.is_favourite}"
              aria-label="${label}: ${escapeHtml(p.name)}">
              ${member.icon("heart")}
            </button>`;
  },

  // Producer card (home, search "Producers" tab, map list)
  producerCard(p, extraButton = "") {
    const sells = p.categories ? escapeHtml(p.categories) : "No products this week";
    const where = p.distance_km != null ? `${p.distance_km} km` : escapeHtml(p.location || "");
    return `
      <li class="card card--row producer-card" data-producer-id="${p.id}">
        ${ui.photo((p.categories || "").split(",")[0], "", p.photo_url)}
        <span class="stack stack--tight card__grow">
          <a class="text-title card__link" href="/producers/${p.id}">${escapeHtml(p.name)}</a>
          <span class="text-caption text-muted">${sells}${where ? " · " + where : ""}</span>
          ${member.rating(p)}
        </span>
        ${extraButton || member.heart(p)}
      </li>`;
  },

  // Product row (home "Popular", search "Products" tab)
  productRow(p) {
    return `
      <li class="card card--row">
        ${ui.photo(p.category, "small", p.photo_url)}
        <span class="stack stack--tight card__grow">
          <span class="text-label">${escapeHtml(p.name)}</span>
          <a class="text-caption text-muted card__link" href="/producers/${p.producer_id}">${escapeHtml(p.producer_name)} · ${escapeHtml(p.location || "")}</a>
        </span>
        <span class="price">
          <span class="price__amount">${ui.money(p.price_cents)}</span>
          <span class="text-caption text-muted">per ${ui.unitLabel(p.unit, 1)}</span>
        </span>
        ${member.addButton(p, true)}
      </li>`;
  },

  // "+" / "Add" button, or "Out of stock"
  addButton(p, round = false) {
    if (p.stock < 1) {
      return `<span class="text-caption text-danger">Out of stock</span>`;
    }
    const label = `Add ${escapeHtml(p.name)} to basket`;
    return round
      ? `<button class="round-button js-add" type="button" data-product-id="${p.id}" aria-label="${label}">${member.icon("plus", "icon--md")}</button>`
      : `<button class="btn btn--primary btn--compact js-add" type="button" data-product-id="${p.id}">
           ${member.icon("plus", "icon--md")} Add<span class="visually-hidden"> ${escapeHtml(p.name)} to basket</span>
         </button>`;
  },

  // Short message at the bottom of the screen ("Tomatoes added to your basket.")
  toast(message, isError = false) {
    let box = document.getElementById("toast");
    if (!box) {
      box = document.createElement("p");
      box.id = "toast";
      box.className = "toast";
      box.setAttribute("role", "status");     // announced by screen readers
      document.body.appendChild(box);
    }
    box.textContent = message;
    box.classList.toggle("toast--error", isError);
    box.hidden = false;
    clearTimeout(member.toastTimer);
    member.toastTimer = setTimeout(() => { box.hidden = true; }, 3000);
  },
};

/*
 * One click listener for the whole page ("event delegation"): it works for
 * every heart and Add button, including ones drawn later by a search.
 */
document.addEventListener("click", async (event) => {
  // --- Favourite heart (FR-14)
  const heart = event.target.closest(".js-favourite");
  if (heart) {
    event.preventDefault();
    const id = heart.dataset.producerId;
    const isOn = heart.getAttribute("aria-pressed") === "true";
    try {
      await api.send(isOn ? "DELETE" : "POST", `/api/member/favourites/${id}`, {});
      // Update every heart for this producer on the page
      document.querySelectorAll(`.js-favourite[data-producer-id="${id}"]`).forEach((h) => {
        h.setAttribute("aria-pressed", String(!isOn));
        if (h.dataset.wide) {
          // The wide button's visible text is its name
          h.querySelector(".js-label").textContent = isOn ? "Add to favourites" : "In your favourites";
        } else {
          const name = (h.getAttribute("aria-label") || "").split(": ").slice(1).join(": ");
          h.setAttribute("aria-label", `${isOn ? "Add to favourites" : "Remove from favourites"}: ${name}`);
        }
      });
      member.toast(isOn ? "Removed from your favourites." : "Added to your favourites.");
    } catch (error) {
      member.toast(error.message, true);
    }
    return;
  }

  // --- Add to basket (FR-11)
  const add = event.target.closest(".js-add");
  if (add) {
    event.preventDefault();
    add.disabled = true;
    try {
      const result = await api.send("POST", "/api/member/basket",
        { product_id: Number(add.dataset.productId), quantity: 1 });
      const counter = document.getElementById("basket-count");
      if (counter) counter.textContent = result.count;
      member.toast(result.message);
    } catch (error) {
      member.toast(error.message, true);
    }
    add.disabled = false;
  }
});
