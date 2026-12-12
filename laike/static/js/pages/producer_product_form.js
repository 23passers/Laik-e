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

// --- Photo picker (optional)
const photoInput = document.getElementById("photo");
const photoPreview = document.getElementById("photo-preview");
const removePhotoButton = document.getElementById("remove-photo");
let newPhoto = null;          // a File chosen now
let removePhoto = false;      // the existing photo should be removed

function showPreview(url) {
  photoPreview.src = url || "";
  photoPreview.hidden = !url;
  removePhotoButton.hidden = !url;
  document.getElementById("photo-label").textContent = url ? "Change photo" : "Add a photo";
}

photoInput.addEventListener("change", () => {
  const file = photoInput.files[0];
  if (!file) return;
  forms.readPhoto(file)                       // checks type and size first
    .then(() => {
      newPhoto = file;
      removePhoto = false;
      showPreview(URL.createObjectURL(file)); // preview without uploading yet
      forms.showError("");
    })
    .catch((error) => {
      forms.showError(error.message);
      photoInput.value = "";
    });
});

removePhotoButton.addEventListener("click", () => {
  newPhoto = null;
  removePhoto = true;
  photoInput.value = "";
  showPreview(null);
});

// After the product is saved: upload the new photo, or remove the old one
async function savePhoto(id) {
  if (newPhoto) {
    const image = await forms.readPhoto(newPhoto);
    await api.send("PUT", `/api/producer/products/${id}/photo`, { image });
  } else if (removePhoto) {
    await api.send("DELETE", `/api/producer/products/${id}/photo`, {});
  }
}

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
  showPreview(p.photo_url);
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
    let id = productId;
    if (productId) {
      await api.send("PUT", `/api/producer/products/${productId}`, data);
    } else {
      id = (await api.send("POST", "/api/producer/products", data)).id;
    }
    try {
      await savePhoto(id);
    } catch (photoError) {
      // The product is saved; only the photo failed. Go to the edit page so
      // the producer can try another photo.
      window.location.href = `/producer/products/${id}/edit?photo_error=${encodeURIComponent(photoError.message)}`;
      return;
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
    const photoError = new URLSearchParams(window.location.search).get("photo_error");
    if (photoError) forms.showError(`The product was saved, but not the photo: ${photoError}`);
  } catch (error) {
    forms.showError(error.message);
    saveButton.disabled = true;
  }
})();
