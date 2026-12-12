/*
 * My orders (M-08, FR-15): every sub-order with its status (FR-20).
 * Delivered orders get "Order again" and "Write review" (FR-16).
 */
function orderCard(o) {
  const delivered = o.status === "DELIVERED";
  const actions = delivered ? `
    <span class="button-pair">
      <button class="btn btn--secondary btn--compact js-again" type="button" data-id="${o.id}">
        Order again<span class="visually-hidden"> from ${escapeHtml(o.producer_name)}</span>
      </button>
      <a class="btn btn--primary btn--compact" href="/producers/${o.producer_id}/review">
        ${o.reviewed ? "Edit review" : "Write review"}<span class="visually-hidden"> for ${escapeHtml(o.producer_name)}</span>
      </a>
    </span>` : "";
  return `
    <li class="card">
      <span class="card__row">
        ${ui.photo(o.category, "tiny")}
        <span class="stack stack--tight card__grow">
          <a class="text-label card__link" href="/producers/${o.producer_id}">${escapeHtml(o.producer_name)} · ${ui.money(o.total_cents)}</a>
          <span class="text-caption text-muted">#${o.id} · ${ui.formatDay(o.created_at)} · ${escapeHtml(o.pickup_name)}</span>
        </span>
        ${ui.orderBadge(o.status)}
      </span>
      <span class="text-caption text-muted">${ui.itemsLine(o.items)}</span>
      ${actions}
    </li>`;
}

async function loadOrders() {
  try {
    const data = await api.get("/api/member/orders");
    document.getElementById("order-list").innerHTML = data.orders.map(orderCard).join("");
    document.getElementById("empty").hidden = data.orders.length > 0;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

document.getElementById("order-list").addEventListener("click", async (event) => {
  const button = event.target.closest(".js-again");
  if (!button) return;
  button.disabled = true;
  try {
    const result = await api.send("POST", `/api/member/orders/${button.dataset.id}/again`, {});
    document.getElementById("basket-count").textContent = result.count;
    member.toast(result.message);
  } catch (error) {
    member.toast(error.message, true);
  }
  button.disabled = false;
});

loadOrders();
