/*
 * Landing page: asks the server where we are in the weekly cycle and
 * highlights that step of "How a week works".
 */
const PHASE_MESSAGES = {
  publish: "Producers are publishing this week's products. You can order until Wednesday 23:59.",
  order: "Last day to order: the market closes tonight at 23:59.",
  pack: "Orders are closed. Producers are packing this week's orders.",
  collect: "Pick-up day! Orders are on their way to the pick-up points.",
  closed: "This week's market is finished. A new one opens on Monday.",
};

async function showWeekStatus() {
  const status = document.getElementById("week-status");
  try {
    const week = await api.get("/api/week");

    let message = PHASE_MESSAGES[week.phase];
    if (week.demo_mode) {
      message += " (Demo mode: the weekly rules are switched off.)";
    }
    status.textContent = message;
    status.className = "notice notice--pending";
    status.hidden = false;

    // Highlight the current step. aria-current tells screen readers too.
    const step = document.querySelector(`.week-step[data-phase="${week.phase}"]`);
    if (step) {
      step.classList.add("is-current");
      step.setAttribute("aria-current", "step");
    }
  } catch (error) {
    status.textContent = error.message;
    status.className = "notice notice--error";
    status.hidden = false;
  }
}

showWeekStatus();
