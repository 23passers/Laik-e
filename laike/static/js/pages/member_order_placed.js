/*
 * Order placed (M-07): confirmation with the pick-up point, one line per
 * sub-order (one per producer), and "pay on delivery" (story M-2).
 */
const orderId = document.getElementById("placed").dataset.orderId;
const numberWords = ["", "one", "two", "three", "four", "five", "six"];

async function loadPlaced() {
  try {
    const data = await api.get(`/api/member/orders/${orderId}`);
    const n = data.sub_orders.length;
    document.getElementById("split-text").textContent = n === 1
      ? "Your order has been sent to the producer. Check My orders to see when it is ready."
      : `Your basket was split into ${numberWords[n] || n} orders, one per producer. Check My orders to see when they are ready.`;

    const p = data.pickup_point;
    document.getElementById("pickup-name").textContent = `Pick-up: ${p.name}`;
    document.getElementById("pickup-details").textContent = [p.hours, p.address].filter(Boolean).join(" · ");

    document.getElementById("sub-orders").innerHTML = data.sub_orders.map((s) => `
      <li class="card card--row">
        ${ui.photo(s.category, "tiny")}
        <span class="stack stack--tight card__grow">
          <span class="text-label">${escapeHtml(s.producer_name)} · ${s.items.length} item${s.items.length === 1 ? "" : "s"}</span>
          <span class="text-caption text-muted">#${s.id} · ${ui.money(s.total_cents)}</span>
        </span>
        ${ui.orderBadge(s.status)}
      </li>`).join("");

    document.getElementById("pay-line").textContent = `Pay ${ui.money(data.total_cents)} on delivery`;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadPlaced();
