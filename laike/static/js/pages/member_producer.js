/*
 * Producer page (M-03): who the producer is, their rating, this week's
 * products with "Add" buttons, the favourite button and the reviews.
 */
const producerId = document.getElementById("producer-page").dataset.producerId;

function stars(rating) {
  // Five stars, the first `rating` of them filled. The text alternative
  // ("4 out of 5 stars") is what screen readers read.
  let html = `<span class="stars" role="img" aria-label="${rating} out of 5 stars">`;
  for (let i = 1; i <= 5; i++) {
    html += member.icon("star", `icon--sm ${i <= rating ? "icon--star" : "icon--star-empty"}`);
  }
  return html + "</span>";
}

function productTile(p) {
  return `
    <li class="product-tile">
      ${p.photo_url
        ? `<img class="product-tile__photo photo-tile" src="${escapeHtml(p.photo_url)}" alt="" loading="lazy">`
        : `<span class="product-tile__photo photo-tile photo-tile--${escapeHtml(p.category.toLowerCase().replace(/\s+/g, "-"))}" aria-hidden="true"></span>`}
      <span class="text-label">${escapeHtml(p.name)}</span>
      <span class="text-caption text-muted">${ui.money(p.price_cents)} / ${ui.unitLabel(p.unit, 1)}</span>
      ${member.addButton(p)}
    </li>`;
}

function reviewCard(r) {
  return `
    <li class="card">
      <span class="card__row">
        <span class="text-label">${escapeHtml(r.member)}</span>
        ${stars(r.rating)}
      </span>
      ${r.comment ? `<p class="text-body text-muted">${escapeHtml(r.comment)}</p>` : ""}
    </li>`;
}

async function loadProducer() {
  try {
    const p = await api.get(`/api/member/producers/${producerId}`);
    document.title = `${p.name} · laik-e`;
    document.getElementById("producer-name").textContent = p.name;
    if (p.photo_url) {
      const banner = document.getElementById("farm-banner");
      banner.outerHTML = `<img class="photo photo--banner" id="farm-banner" src="${escapeHtml(p.photo_url)}"
                            alt="Photo of ${escapeHtml(p.farm_name)}">`;
    }
    document.getElementById("producer-place").innerHTML =
      `${member.icon("pin", "icon--sm")} ${escapeHtml(p.farm_name)}${p.location ? " · " + escapeHtml(p.location) : ""}`;
    document.getElementById("producer-rating").innerHTML = member.rating(p, true);

    const description = document.getElementById("producer-description");
    description.textContent = p.description || "";
    description.hidden = !p.description;

    const fav = document.getElementById("favourite-button");
    fav.dataset.producerId = p.id;
    fav.setAttribute("aria-pressed", String(p.is_favourite));
    fav.querySelector(".js-label").textContent = p.is_favourite ? "In your favourites" : "Add to favourites";

    document.getElementById("product-grid").innerHTML = p.products.map(productTile).join("");
    document.getElementById("no-products").hidden = p.products.length > 0;
    document.getElementById("review-list").innerHTML = p.reviews.map(reviewCard).join("");
    document.getElementById("no-reviews").hidden = p.reviews.length > 0;
    document.getElementById("producer").hidden = false;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadProducer();
