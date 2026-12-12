/*
 * Order history (PR-05, FR-8): orders that have left the farm.
 * Chips: All (picked up + delivered), Delivered, This month.
 */
const historyList = document.getElementById("history-list");
const resultCount = document.getElementById("result-count");

function historyCard(o) {
  const day = o.delivered_at || o.picked_up_at || o.created_at;
  return `
    <li class="card">
      <span class="card__row">
        <span class="text-label">#${o.id} · ${escapeHtml(o.member)}</span>
        ${ui.orderBadge(o.status)}
      </span>
      <span class="text-caption text-muted">${ui.itemsLine(o.items)}</span>
      <span class="card__row">
        <span class="text-caption text-muted">${ui.formatDay(day)}</span>
        <span class="text-title">${ui.money(o.total_cents)}</span>
      </span>
    </li>`;
}

async function loadHistory(filter) {
  try {
    const data = await api.get(`/api/producer/orders/history?filter=${encodeURIComponent(filter)}`);
    historyList.innerHTML = data.orders.map(historyCard).join("");
    const n = data.orders.length;
    resultCount.textContent = n === 0 ? "No orders to show." : `${n} order${n === 1 ? "" : "s"}`;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

document.querySelectorAll(".chip-button").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.querySelectorAll(".chip-button").forEach((c) => c.setAttribute("aria-pressed", "false"));
    chip.setAttribute("aria-pressed", "true");
    loadHistory(chip.dataset.filter);
  });
});

loadHistory("all");
