/*
 * Order details (TR-03): where to collect it, where to deliver it, what is
 * inside, and one extra-large button for the next step:
 *   READY      -> "Mark as picked up"  (FR-18)
 *   PICKED_UP  -> "Mark as delivered"  (FR-19)
 */
const orderId = document.getElementById("order-page").dataset.orderId;
const actionButton = document.getElementById("action-button");
const checkIcon = `<svg class="icon icon--md" aria-hidden="true"><use href="/static/img/icons.svg#circle-check"></use></svg>`;

function showOrder(o) {
  document.getElementById("order").hidden = false;
  document.getElementById("order-title").textContent = `Order #${o.id}`;
  document.getElementById("order-badge").innerHTML = ui.orderBadge(o.status);
  document.getElementById("collect-from").textContent =
    `${o.farm_name} (${o.producer_name})${o.location ? ", " + o.location : ""}`;
  document.getElementById("deliver-to").textContent =
    `${o.pickup_name}, ${o.pickup_address}${o.pickup_hours ? " · " + o.pickup_hours : ""}`;
  const n = o.items.length;
  document.getElementById("contents").innerHTML =
    `${n} item${n === 1 ? "" : "s"}: ${ui.itemsLine(o.items)}`;

  actionButton.hidden = false;
  actionButton.disabled = false;
  if (o.status === "READY") {
    actionButton.innerHTML = `${checkIcon} Mark as picked up`;
    actionButton.dataset.action = "pickup";
  } else if (o.status === "PICKED_UP" && o.mine) {
    actionButton.innerHTML = `${checkIcon} Mark as delivered`;
    actionButton.dataset.action = "deliver";
  } else {
    actionButton.hidden = true;
  }
}

async function loadOrder() {
  try {
    showOrder(await api.get(`/api/transporter/orders/${orderId}`));
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

actionButton.addEventListener("click", async () => {
  const action = actionButton.dataset.action;
  actionButton.disabled = true;
  try {
    await api.send("POST", `/api/transporter/orders/${orderId}/${action}`, {});
    ui.notice(document.getElementById("action-message"), action === "pickup"
      ? `Order #${orderId} is picked up. The producer and the member can see it is on its way.`
      : `Order #${orderId} is delivered. The member can now collect it.`);
    await loadOrder();
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
    actionButton.disabled = false;
  }
});

loadOrder();
