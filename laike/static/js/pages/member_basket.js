/*
 * Basket (M-05, FR-11): products from several producers in one basket,
 * grouped by producer, because each producer becomes its own sub-order.
 */
const words = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"];

function itemRow(i) {
  const max = Math.min(i.stock, 100);
  return `
    <li class="basket-item">
      <span class="stack stack--tight card__grow">
        <span class="text-label">${escapeHtml(i.name)}</span>
        <span class="text-caption text-muted">${i.quantity} ${ui.unitLabel(i.unit, i.quantity)} · ${ui.money(i.price_cents)} each</span>
      </span>
      <span class="stepper" role="group" aria-label="Quantity of ${escapeHtml(i.name)}">
        <button class="stepper__button js-qty" type="button" data-product-id="${i.product_id}"
                data-quantity="${i.quantity - 1}"
                aria-label="${i.quantity === 1 ? "Remove" : "One less"} ${escapeHtml(i.name)}">
          ${member.icon(i.quantity === 1 ? "x" : "minus", "icon--sm")}
        </button>
        <span class="stepper__value" aria-live="polite">${i.quantity}</span>
        <button class="stepper__button js-qty" type="button" data-product-id="${i.product_id}"
                data-quantity="${i.quantity + 1}" ${i.quantity >= max ? "disabled" : ""}
                aria-label="One more ${escapeHtml(i.name)}">
          ${member.icon("plus", "icon--sm")}
        </button>
      </span>
      <span class="text-label basket-item__price">${ui.money(i.line_cents)}</span>
    </li>`;
}

function producerGroup(p) {
  return `
    <li class="card">
      <span class="card__row card__row--start">
        ${ui.photo(p.category, "tiny")}
        <a class="text-title card__link" href="/producers/${p.producer_id}">${escapeHtml(p.producer_name)}</a>
      </span>
      <ul class="basket-items">${p.items.map(itemRow).join("")}</ul>
    </li>`;
}

async function loadBasket() {
  try {
    const data = await api.get("/api/member/basket");

    const deadline = document.getElementById("deadline");
    document.getElementById("deadline-text").textContent = data.ordering_open
      ? "Order by Wednesday 23:59"
      : "Ordering is closed this week. Your basket is kept for Monday.";
    deadline.className = "notice notice--pending";
    deadline.hidden = false;

    if (data.removed.length) {
      ui.notice(document.getElementById("removed"),
        `No longer available and removed from your basket: ${data.removed.join(", ")}.`);
    }

    document.getElementById("basket-count").textContent = data.count;
    const empty = data.producers.length === 0;
    document.getElementById("empty").hidden = !empty;
    document.getElementById("basket").hidden = empty;
    if (empty) return;

    document.getElementById("groups").innerHTML = data.producers.map(producerGroup).join("");
    const n = data.producers.length;
    document.getElementById("split-text").textContent = n === 1
      ? "One order, from one producer"
      : `Split into ${words[n] || n} orders, one per producer`;
    document.getElementById("total").textContent = ui.money(data.total_cents);
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

// − and + buttons (one listener for all of them)
document.getElementById("groups").addEventListener("click", async (event) => {
  const button = event.target.closest(".js-qty");
  if (!button) return;
  button.disabled = true;
  try {
    await api.send("PUT", `/api/member/basket/${button.dataset.productId}`,
      { quantity: Number(button.dataset.quantity) });
    await loadBasket();
  } catch (error) {
    member.toast(error.message, true);
    button.disabled = false;
  }
});

loadBasket();
