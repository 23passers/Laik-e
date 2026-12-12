/*
 * Favourite producers (M-10, FR-14). Tapping a heart removes the producer
 * (the heart itself is handled in member.js); the card then disappears.
 */
async function loadFavourites() {
  try {
    const data = await api.get("/api/member/favourites");
    document.getElementById("favourite-list").innerHTML =
      data.producers.map((p) => member.producerCard(p)).join("");
    const none = data.producers.length === 0;
    document.getElementById("empty").hidden = !none;
    document.getElementById("hint").hidden = none;
  } catch (error) {
    ui.notice(document.getElementById("load-error"), error.message);
  }
}

// After member.js has removed the favourite, reload the list
document.getElementById("favourite-list").addEventListener("click", (event) => {
  if (event.target.closest(".js-favourite")) setTimeout(loadFavourites, 400);
});

loadFavourites();
