/*
 * Checkout (M-06): choose a pick-up point (FR-12) and confirm.
 * The server checks again that ordering is open (FR-13) and that there is
 * enough stock, and splits the basket into one sub-order per producer.
 */
const checkoutForm = document.getElementById("checkout-form");
const confirmButton = document.getElementById("confirm-button");

function pickupOption(p, checked) {
  return `
    <label class="choice-card">
      <input type="radio" name="pickup_point_id" value="${p.id}" ${checked ? "checked" : ""}>
      <span class="stack stack--tight">
        <span class="text-label">${escapeHtml(p.name)}</span>
        <span class="text-caption text-muted">${escapeHtml(p.address)}${p.hours ? " · " + escapeHtml(p.hours) : ""}</span>
      </span>
    </label>`;
}

async function loadCheckout() {
  try {
    const [points, basket] = await Promise.all([
      api.get("/api/member/pickup-points"),
      api.get("/api/member/basket"),
    ]);
    if (basket.producers.length === 0) {           // nothing to order
      window.location.href = "/basket";
      return;
    }
    document.getElementById("pickup-list").innerHTML =
      points.pickup_points.map((p, i) => pickupOption(p, i === 0)).join("");
    const n = basket.producers.length;
    document.getElementById("total-label").textContent = `Total · ${n} order${n === 1 ? "" : "s"}`;
    document.getElementById("total").textContent = ui.money(basket.total_cents);
    document.getElementById("closed").hidden = basket.ordering_open;
    confirmButton.disabled = !basket.ordering_open;
  } catch (error) {
    forms.showError(error.message);
  }
}

checkoutForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = forms.values(checkoutForm);
  if (!data.pickup_point_id) {
    forms.showError("Please choose a pick-up point.");
    return;
  }
  forms.setBusy(confirmButton, true, "Placing your order…");
  forms.showError("");
  try {
    const result = await api.send("POST", "/api/member/orders",
      { pickup_point_id: Number(data.pickup_point_id) });
    window.location.href = `/orders/${result.order_id}/placed`;
  } catch (error) {
    forms.showError(error.message);
    forms.setBusy(confirmButton, false);
  }
});

loadCheckout();
