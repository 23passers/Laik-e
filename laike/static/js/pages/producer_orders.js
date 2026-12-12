/*
 * Pending orders (PR-04, FR-6 and FR-7).
 * PENDING orders have a "Mark as ready" button; READY orders show
 * "Waiting for the courier" until the transporter picks them up.
 */
const icons = "/static/img/icons.svg";

function orderCard(o) {
  const action = o.status === "PENDING"
    ? `<button class="btn btn--primary js-ready" type="button" data-id="${o.id}">
         <svg class="icon icon--md" aria-hidden="true"><use href="${icons}#circle-check"></use></svg>
         Mark #${o.id} as ready
       </button>`
    : `<p class="notice notice--ready">
         <svg class="icon icon--md" aria-hidden="true"><use href="${icons}#truck"></use></svg>
         Waiting for the courier
       </p>`;
  return `
    <li class="card">
      <span class="card__row">
        <span class="text-title">#${o.id} · ${escapeHtml(o.member)}</span>
        ${ui.orderBadge(o.status)}
      </span>
      <span class="text-body">${ui.itemsLine(o.items)}</span>
      <span class="meta-line">
        <svg class="icon icon--sm" aria-hidden="true"><use href="${icons}#pin"></use></svg>
        ${escapeHtml(o.pickup_name)} pick-up point
      </span>
      ${action}
    </li>`;
}

async function loadOrders() {
  try {
    const data = await api.get("/api/producer/orders/pending");
    document.getElementById("order-list").innerHTML = data.orders.map(orderCard).join("");
    document.getElementById("empty").hidden = data.orders.length > 0;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

// One click listener for the whole list ("event delegation"): it also works
// for buttons that are added later when the list is redrawn.
document.getElementById("order-list").addEventListener("click", async (event) => {
  const button = event.target.closest(".js-ready");
  if (!button) return;
  const id = button.dataset.id;
  forms.setBusy(button, true, "Saving…");
  try {
    await api.send("POST", `/api/producer/orders/${id}/ready`, {});
    ui.notice(document.getElementById("action-message"),
      `Order #${id} is ready. The courier can now see it.`);
    await loadOrders();
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
    forms.setBusy(button, false);
  }
});

loadOrders();
