/*
 * Ready orders (TR-02, FR-17): only READY orders, grouped by farm, each
 * showing its pick-up point. "Picked up all" marks every order of that
 * farm as PICKED UP in one tap (FR-18, story T-2).
 */
const icons = "/static/img/icons.svg";

// A link that opens the farm in OpenStreetMap (new tab), for directions
function mapLink(f) {
  if (f.latitude == null) return "";
  const url = `https://www.openstreetmap.org/?mlat=${f.latitude}&mlon=${f.longitude}#map=14/${f.latitude}/${f.longitude}`;
  return `<a class="text-label link" href="${url}" target="_blank" rel="noopener">
            Open in map<span class="visually-hidden"> (opens in a new tab)</span></a>`;
}

function farmCard(f) {
  const rows = f.orders.map((o) => `
    <li class="card__row">
      <a class="text-label card__link" href="/transporter/orders/${o.id}">
        #${o.id} → ${escapeHtml(o.pickup_name)}
        <span class="visually-hidden">, ${o.item_count} item${o.item_count === 1 ? "" : "s"}</span>
      </a>
      ${ui.orderBadge(o.status)}
    </li>`).join("");
  return `
    <li class="card">
      <span class="card__row card__row--start">
        <svg class="icon icon--md" aria-hidden="true"><use href="${icons}#pin"></use></svg>
        <span class="text-title">${escapeHtml(f.farm_name)}${f.location ? ", " + escapeHtml(f.location) : ""}</span>
      </span>
      <span class="text-caption text-muted">${escapeHtml(f.producer_name)}</span>
      ${mapLink(f)}
      <ul class="order-rows">${rows}</ul>
      <button class="btn btn--primary btn--large js-pickup-all" type="button" data-producer-id="${f.producer_id}">
        <svg class="icon icon--md" aria-hidden="true"><use href="${icons}#circle-check"></use></svg>
        Picked up all (${f.orders.length})<span class="visually-hidden"> at ${escapeHtml(f.farm_name)}</span>
      </button>
    </li>`;
}

async function loadReady() {
  try {
    const data = await api.get("/api/transporter/ready");
    document.getElementById("farm-list").innerHTML = data.farms.map(farmCard).join("");
    document.getElementById("empty").hidden = data.farms.length > 0;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

document.getElementById("farm-list").addEventListener("click", async (event) => {
  const button = event.target.closest(".js-pickup-all");
  if (!button) return;
  forms.setBusy(button, true, "Saving…");
  try {
    const result = await api.send("POST", `/api/transporter/farms/${button.dataset.producerId}/pickup`, {});
    ui.notice(document.getElementById("action-message"),
      `${result.picked_up} order${result.picked_up === 1 ? "" : "s"} picked up. They are now in transit.`);
    await loadReady();
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
    forms.setBusy(button, false);
  }
});

loadReady();
