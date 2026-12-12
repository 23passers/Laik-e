/*
 * Friday route (TR-01): the driver's numbers for today.
 */
async function loadRoute() {
  try {
    const data = await api.get("/api/transporter/dashboard");
    document.getElementById("driver").textContent = `Driver: ${data.driver}`;
    document.getElementById("stat-ready").textContent = data.ready_orders;
    document.getElementById("stat-farms").textContent = data.farms;
    document.getElementById("stat-transit").textContent = data.in_transit;
    document.getElementById("stat-points").textContent = data.pickup_points;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

loadRoute();
