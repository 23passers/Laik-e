/*
 * In transit (TR-04, FR-19): orders in the van, grouped by the pick-up
 * point they go to. "Delivered" marks one order as DELIVERED; orders
 * delivered today stay on the list with a green badge.
 */
const pinIcon = `<svg class="icon icon--md" aria-hidden="true"><use href="/static/img/icons.svg#pin"></use></svg>`;

function pointCard(p) {
  const rows = p.orders.map((o) => `
    <li class="card__row">
      <span class="card__row card__row--start">
        <a class="text-label card__link" href="/transporter/orders/${o.id}">#${o.id}</a>
        ${ui.orderBadge(o.status)}
      </span>
      ${o.status === "PICKED_UP"
        ? `<button class="btn btn--primary btn--small js-deliver" type="button" data-id="${o.id}">
             Delivered<span class="visually-hidden"> #${o.id}</span></button>`
        : ""}
    </li>`).join("");
  return `
    <li class="card">
      <span class="card__row card__row--start">
        ${pinIcon}
        <span class="text-title">${escapeHtml(p.name)} · ${escapeHtml(p.address)}</span>
      </span>
      ${p.hours ? `<span class="text-caption text-muted">Open ${escapeHtml(p.hours)}</span>` : ""}
      <ul class="order-rows">${rows}</ul>
    </li>`;
}

async function loadTransit() {
  try {
    const data = await api.get("/api/transporter/transit");
    document.getElementById("point-list").innerHTML = data.points.map(pointCard).join("");
    document.getElementById("empty").hidden = data.points.length > 0;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

document.getElementById("point-list").addEventListener("click", async (event) => {
  const button = event.target.closest(".js-deliver");
  if (!button) return;
  forms.setBusy(button, true, "Saving…");
  try {
    await api.send("POST", `/api/transporter/orders/${button.dataset.id}/deliver`, {});
    ui.notice(document.getElementById("action-message"),
      `Order #${button.dataset.id} is delivered. The member can now collect it.`);
    await loadTransit();
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
    forms.setBusy(button, false);
  }
});

loadTransit();
