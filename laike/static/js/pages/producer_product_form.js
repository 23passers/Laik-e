/*
 * Add / Edit product (PR-03).
 * FR-3: all the product details in one form.
 * FR-4: edit price and stock, or delete the product.
 * FR-5: adding and changing only Monday–Tuesday (the server enforces it;
 *       the page just explains it and disables the button).
 * The same page is used for adding and editing: data-product-id is empty
 * when adding.
 */
const productForm = document.getElementById("product-form");
const productId = productForm.dataset.productId;
const saveButton = document.getElementById("save-button");

async function loadCategories() {
  const data = await api.get("/api/categories");
  const select = productForm.category_id;
  for (const c of data.categories) {
    select.add(new Option(c.name, c.id));      // new Option() escapes the text
  }
}

async function loadWeek() {
  const week = await api.get("/api/week");
  document.getElementById("closed-notice").hidden = week.publishing_open;
  saveButton.disabled = !week.publishing_open;
}

async function loadProduct() {
  const p = await api.get(`/api/producer/products/${productId}`);
  productForm.name.value = p.name;
  productForm.category_id.value = p.category_id;
  productForm.price.value = (p.price_cents / 100).toFixed(2);
  productForm.unit.value = p.unit;
  productForm.stock.value = p.stock;
  productForm.description.value = p.description || "";
  document.getElementById("confirm-name") && (document.getElementById("confirm-name").textContent = p.name);
}

function checkProductForm(data) {
  if (data.name.trim().length < 2) return "Please enter the product name.";
  if (!data.category_id) return "Please choose a category.";
  const price = Number(String(data.price).replace(",", "."));
  if (!data.price || Number.isNaN(price) || price < 0.01) return "Please enter a price, for example 2.20.";
  if (data.stock === "" || !Number.isInteger(Number(data.stock)) || Number(data.stock) < 0) {
    return "Please enter the stock as a whole number.";
  }
  return "";
}

productForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = forms.values(productForm);
  const problem = checkProductForm(data);
  if (problem) {
    forms.showError(problem);
    return;
  }

  forms.setBusy(saveButton, true, "Saving…");
  forms.showError("");
  try {
    if (productId) {
      await api.send("PUT", `/api/producer/products/${productId}`, data);
    } else {
      await api.send("POST", "/api/producer/products", data);
    }
    window.location.href = "/producer/products";
  } catch (error) {
    forms.showError(error.message);
    forms.setBusy(saveButton, false);
  }
});

// --- Delete (edit page only), with a confirmation first
const deleteButton = document.getElementById("delete-button");
if (deleteButton) {
  const dialog = document.getElementById("confirm-delete");
  deleteButton.addEventListener("click", () => {
    dialog.showModal();
    document.getElementById("confirm-cancel").focus();
  });
  document.getElementById("confirm-cancel").addEventListener("click", () => dialog.close());
  document.getElementById("confirm-ok").addEventListener("click", async () => {
    dialog.close();
    try {
      await api.send("DELETE", `/api/producer/products/${productId}`, {});
      window.location.href = "/producer/products";
    } catch (error) {
      forms.showError(error.message);
    }
  });
}

// Load everything; the categories must be in the list before the product
// is loaded, so its category can be selected.
(async () => {
  try {
    await loadCategories();
    await loadWeek();
    if (productId) await loadProduct();
  } catch (error) {
    forms.showError(error.message);
    saveButton.disabled = true;
  }
})();
