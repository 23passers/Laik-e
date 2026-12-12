/*
 * Write review (M-09, FR-16). Only allowed after receiving an order from
 * this producer; writing again replaces the earlier review.
 */
const reviewForm = document.getElementById("review-form");
const producerId = reviewForm.dataset.producerId;
const submitButton = document.getElementById("submit-button");

async function loadReview() {
  try {
    const data = await api.get(`/api/member/reviews/${producerId}`);
    document.getElementById("review-title").textContent = `Review ${data.producer_name}`;
    document.title = `Review ${data.producer_name} · laik-e`;

    if (!data.allowed) {
      forms.showError("You can review this producer after you have received an order from them.");
      submitButton.disabled = true;
      return;
    }
    const day = data.last_order.delivered_at || data.last_order.created_at;
    document.getElementById("order-line").textContent = `Order of ${ui.formatDay(day)} · delivered`;

    if (data.review) {                         // editing an earlier review
      reviewForm.querySelector(`#star-${data.review.rating}`).checked = true;
      reviewForm.comment.value = data.review.comment || "";
      submitButton.textContent = "Update review";
    }
  } catch (error) {
    forms.showError(error.message);
    submitButton.disabled = true;
  }
}

reviewForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = forms.values(reviewForm);
  if (!data.rating) {
    forms.showError("Please choose from 1 to 5 stars.");
    return;
  }
  forms.setBusy(submitButton, true, "Saving…");
  forms.showError("");
  try {
    const result = await api.send("PUT", `/api/member/reviews/${producerId}`,
      { rating: Number(data.rating), comment: data.comment });
    ui.notice(document.getElementById("form-success"), result.message);
    setTimeout(() => { window.location.href = `/producers/${producerId}`; }, 1200);
  } catch (error) {
    forms.showError(error.message);
    forms.setBusy(submitButton, false);
  }
});

loadReview();
