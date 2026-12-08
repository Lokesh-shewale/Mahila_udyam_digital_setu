/* =========================================
   MAHILA UDYAM SETU
   PRODUCTS JAVASCRIPT
========================================= */

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";

let allProducts = [];
let editingProductId = null;


document.addEventListener("DOMContentLoaded", () => {
    initializeProducts();
});


/* =========================================
   INITIALIZE
========================================= */

async function initializeProducts() {

    const token = localStorage.getItem("access_token");

    if (!token) {
        window.location.href = "login.html";
        return;
    }

    initializeMobileSidebar();
    initializeLogout();
    initializeSearch();
    initializeProductModal();

    await loadProducts(token);
}


/* =========================================
   LOAD PRODUCTS
========================================= */

async function loadProducts(token) {

    const tableBody =
        document.getElementById("productsTableBody");

    const emptyState =
        document.getElementById("productsEmpty");


    if (tableBody) {

        tableBody.innerHTML = `
            <tr>
                <td colspan="7"
                    style="text-align:center; padding:40px;">

                    <i class="fa-solid fa-spinner fa-spin"></i>

                    Loading products...

                </td>
            </tr>
        `;

    }


    if (emptyState) {
        emptyState.style.display = "none";
    }


    try {

        const response = await fetch(
            `${API_BASE_URL}/products`, {
                method: "GET",

                headers: {
                    "Authorization": `Bearer ${token}`,

                    "Content-Type": "application/json"
                }
            }
        );


        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                `Products request failed: ${response.status}`
            );

        }


        const data =
            await response.json();


        console.log(
            "Products API response:",
            data
        );


        allProducts =
            Array.isArray(data) ?
            data : [];


        renderProducts(allProducts);


    } catch (error) {

        console.error(
            "Could not load products:",
            error
        );


        if (tableBody) {

            tableBody.innerHTML = `
                <tr>
                    <td colspan="7"
                        style="text-align:center; padding:40px;">

                        Unable to load products.
                        Please refresh the page.

                    </td>
                </tr>
            `;

        }


        showMessage(
            "Unable to load products. Please try again.",
            "error"
        );

    }

}


/* =========================================
   RENDER PRODUCTS
========================================= */

function renderProducts(products) {

    const tableBody =
        document.getElementById(
            "productsTableBody"
        );


    const emptyState =
        document.getElementById(
            "productsEmpty"
        );


    if (!tableBody) {
        return;
    }


    updateProductCount(
        products.length
    );


    if (products.length === 0) {

        tableBody.innerHTML = "";


        if (emptyState) {

            emptyState.style.display =
                "block";

        }


        return;

    }


    if (emptyState) {

        emptyState.style.display =
            "none";

    }


    tableBody.innerHTML =
        products
        .map(product =>
            createProductRow(product)
        )
        .join("");

}


/* =========================================
   CREATE PRODUCT ROW
========================================= */

function createProductRow(product) {

    const stock =
        Number(
            product.stock_quantity || 0
        );


    const threshold =
        Number(
            product.low_stock_threshold || 0
        );


    let stockClass =
        "stock-normal";


    if (stock === 0) {

        stockClass =
            "stock-out";

    } else if (stock <= threshold) {

        stockClass =
            "stock-low";

    }


    const status =
        String(
            product.status || ""
        ).toUpperCase();


    const statusClass =
        status === "ACTIVE" ?
        "status-active" :
        "status-inactive";


    return `
        <tr>

            <td>

                <div class="product-name">

                    <div class="product-icon">
                        <i class="fa-solid fa-box"></i>
                    </div>

                    <div>

                        <strong>
                            ${escapeHtml(
                                product.name ||
                                "Unnamed Product"
                            )}
                        </strong>

                        ${
                            product.description
                                ? `
                                    <div class="product-description">
                                        ${escapeHtml(
                                            product.description
                                        )}
                                    </div>
                                  `
                                : ""
                        }

                    </div>

                </div>

            </td>


            <td>
                ${escapeHtml(
                    product.category || "—"
                )}
            </td>


            <td>
                ${escapeHtml(
                    product.sku || "—"
                )}
            </td>


            <td>
                ${formatCurrency(
                    product.price
                )}
            </td>


            <td>

                <span class="${stockClass}">

                    ${formatNumber(stock)}

                    ${escapeHtml(
                        product.unit || "piece"
                    )}

                </span>

            </td>


            <td>

                <span class="status-badge ${statusClass}">

                    ${escapeHtml(
                        status || "UNKNOWN"
                    )}

                </span>

            </td>


            <td>

                <div class="product-actions">

                    <button
                        type="button"
                        class="product-action-btn edit-product-btn"
                        onclick="openEditProduct(${Number(product.id)})"
                        title="Edit product"
                    >

                        <i class="fa-solid fa-pen"></i>

                    </button>


                    <button
                        type="button"
                        class="product-action-btn delete-product-btn"
                        onclick="deleteProduct(${Number(product.id)})"
                        title="Delete product"
                    >

                        <i class="fa-solid fa-trash"></i>

                    </button>

                </div>

            </td>

        </tr>
    `;

}


/* =========================================
   PRODUCT COUNT
========================================= */

function updateProductCount(count) {

    const element =
        document.getElementById(
            "productCount"
        );


    if (!element) {
        return;
    }


    element.textContent =
        `${formatNumber(count)} product${
            count === 1 ? "" : "s"
        }`;

}


/* =========================================
   SEARCH
========================================= */

function initializeSearch() {

    const searchInput =
        document.getElementById(
            "productSearch"
        );


    if (!searchInput) {
        return;
    }


    searchInput.addEventListener(
        "input",
        () => {

            const searchTerm =
                searchInput.value
                    .trim()
                    .toLowerCase();


            if (!searchTerm) {

                renderProducts(
                    allProducts
                );

                return;

            }


            const filteredProducts =
                allProducts.filter(
                    product => {

                        return [
                            product.name,
                            product.category,
                            product.sku,
                            product.description
                        ]
                            .filter(Boolean)
                            .some(value =>
                                String(value)
                                    .toLowerCase()
                                    .includes(
                                        searchTerm
                                    )
                            );

                    }
                );


            renderProducts(
                filteredProducts
            );

        }
    );

}


/* =========================================
   PRODUCT MODAL INITIALIZATION
========================================= */

function initializeProductModal() {

    const addButtons = [

        document.getElementById(
            "addProductButton"
        ),

        document.getElementById(
            "emptyAddProductButton"
        )

    ];


    addButtons.forEach(button => {

        if (button) {

            button.addEventListener(
                "click",
                openProductModal
            );

        }

    });


    const closeButton =
        document.getElementById(
            "closeProductModal"
        );


    const cancelButton =
        document.getElementById(
            "cancelProductButton"
        );


    const overlay =
        document.getElementById(
            "productModalOverlay"
        );


    const form =
        document.getElementById(
            "addProductForm"
        );


    if (closeButton) {

        closeButton.addEventListener(
            "click",
            closeProductModal
        );

    }


    if (cancelButton) {

        cancelButton.addEventListener(
            "click",
            closeProductModal
        );

    }


    if (overlay) {

        overlay.addEventListener(
            "click",
            closeProductModal
        );

    }


    if (form) {

        form.addEventListener(
            "submit",
            handleProductSubmit
        );

    }

}


/* =========================================
   OPEN PRODUCT MODAL
========================================= */

function openProductModal() {

    const modal =
        document.getElementById(
            "productModal"
        );


    if (!modal) {
        return;
    }


    editingProductId = null;


    clearProductForm();


    const title =
        modal.querySelector(
            ".product-modal-header h2"
        );


    const description =
        modal.querySelector(
            ".product-modal-header p"
        );


    const saveButton =
        document.getElementById(
            "saveProductButton"
        );


    if (title) {

        title.textContent =
            "Add Product";

    }


    if (description) {

        description.textContent =
            "Enter the details of your new product.";

    }


    if (saveButton) {

        saveButton.innerHTML =
            '<i class="fa-solid fa-plus"></i> Add Product';

    }


    modal.classList.add(
        "show"
    );


    const nameInput =
        document.getElementById(
            "productName"
        );


    if (nameInput) {

        setTimeout(
            () => nameInput.focus(),
            100
        );

    }

}


/* =========================================
   CLOSE PRODUCT MODAL
========================================= */

function closeProductModal() {

    const modal =
        document.getElementById(
            "productModal"
        );


    if (!modal) {
        return;
    }


    modal.classList.remove(
        "show"
    );


    editingProductId =
        null;


    hideProductFormError();

}


/* =========================================
   CLEAR FORM
========================================= */

function clearProductForm() {

    const form =
        document.getElementById(
            "addProductForm"
        );


    if (form) {

        form.reset();

    }


    const lowStockInput =
        document.getElementById(
            "productLowStock"
        );


    const statusInput =
        document.getElementById(
            "productStatus"
        );


    const unitInput =
        document.getElementById(
            "productUnit"
        );


    if (lowStockInput) {

        lowStockInput.value =
            5;

    }


    if (statusInput) {

        statusInput.value =
            "ACTIVE";

    }


    if (unitInput) {

        unitInput.value =
            "piece";

    }


    hideProductFormError();

}


/* =========================================
   SUBMIT PRODUCT
========================================= */

async function handleProductSubmit(
    event
) {

    event.preventDefault();


    const token =
        localStorage.getItem(
            "access_token"
        );


    if (!token) {

        window.location.href =
            "login.html";

        return;

    }


    const productName =
        document
            .getElementById(
                "productName"
            )
            ?.value
            .trim() || "";


    const description =
        document
            .getElementById(
                "productDescription"
            )
            ?.value
            .trim() || "";


    const category =
        document
            .getElementById(
                "productCategory"
            )
            ?.value
            .trim() || "";


    const sku =
        document
            .getElementById(
                "productSku"
            )
            ?.value
            .trim() || "";


    const price =
        Number(
            document
                .getElementById(
                    "productPrice"
                )
                ?.value
        );


    const stockQuantity =
        Number(
            document
                .getElementById(
                    "productStock"
                )
                ?.value
        );


    const lowStockThreshold =
        Number(
            document
                .getElementById(
                    "productLowStock"
                )
                ?.value
        );


    const unit =
        document
            .getElementById(
                "productUnit"
            )
            ?.value ||
        "piece";


    const status =
        document
            .getElementById(
                "productStatus"
            )
            ?.value ||
        "ACTIVE";


    if (!productName) {

        showProductFormError(
            "Product name is required."
        );

        return;

    }


    if (
        Number.isNaN(price) ||
        price < 0
    ) {

        showProductFormError(
            "Please enter a valid price."
        );

        return;

    }


    if (
        Number.isNaN(stockQuantity) ||
        stockQuantity < 0
    ) {

        showProductFormError(
            "Please enter a valid stock quantity."
        );

        return;

    }


    if (
        Number.isNaN(
            lowStockThreshold
        ) ||
        lowStockThreshold < 0
    ) {

        showProductFormError(
            "Please enter a valid low-stock threshold."
        );

        return;

    }


    const productData = {

        name:
            productName,

        description:
            description || null,

        category:
            category || null,

        sku:
            sku || null,

        price,

        stock_quantity:
            stockQuantity,

        low_stock_threshold:
            lowStockThreshold,

        unit,

        status

    };


    const saveButton =
        document.getElementById(
            "saveProductButton"
        );


    const isEditing =
        editingProductId !== null;


    try {

        if (saveButton) {

            saveButton.disabled =
                true;


            saveButton.innerHTML =
                '<i class="fa-solid fa-spinner fa-spin"></i> Saving...';

        }


        const url =
            isEditing
                ? `${API_BASE_URL}/products/${editingProductId}`
                : `${API_BASE_URL}/products`;


        const response =
            await fetch(
                url,
                {
                    method:
                        isEditing
                            ? "PUT"
                            : "POST",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    },

                    body:
                        JSON.stringify(
                            productData
                        )

                }
            );


        if (
            response.status === 401
        ) {

            logoutUser();

            return;

        }


        const responseData =
            await response.json();


        console.log(
            isEditing
                ? "Update Product API response:"
                : "Add Product API response:",
            responseData
        );


        if (!response.ok) {

            let message =
                isEditing
                    ? "Could not update product."
                    : "Could not add product.";


            if (responseData.detail) {

                if (
                    Array.isArray(
                        responseData.detail
                    )
                ) {

                    message =
                        responseData.detail
                            .map(
                                error =>
                                    error.msg ||
                                    "Invalid value"
                            )
                            .join(", ");

                } else {

                    message =
                        responseData.detail;

                }

            }


            throw new Error(
                message
            );

        }


        closeProductModal();


        await loadProducts(
            token
        );


        showMessage(

            isEditing
                ? "Product updated successfully."
                : "Product added successfully.",

            "success"

        );


    } catch (error) {

        console.error(
            "Could not save product:",
            error
        );


        showProductFormError(
            error.message ||
            "Could not save product."
        );


    } finally {

        if (saveButton) {

            saveButton.disabled =
                false;


            saveButton.innerHTML =
                isEditing

                    ? '<i class="fa-solid fa-pen"></i> Update Product'

                    : '<i class="fa-solid fa-plus"></i> Add Product';

        }

    }

}


/* =========================================
   EDIT PRODUCT
========================================= */

function openEditProduct(
    productId
) {

    const product =
        allProducts.find(
            item =>
                Number(item.id) ===
                Number(productId)
        );


    if (!product) {

        showMessage(
            "Product not found.",
            "error"
        );

        return;

    }


    const modal =
        document.getElementById(
            "productModal"
        );


    if (!modal) {
        return;
    }


    editingProductId =
        Number(product.id);


    document.getElementById(
        "productName"
    ).value =
        product.name || "";


    document.getElementById(
        "productDescription"
    ).value =
        product.description || "";


    document.getElementById(
        "productCategory"
    ).value =
        product.category || "";


    document.getElementById(
        "productSku"
    ).value =
        product.sku || "";


    document.getElementById(
        "productPrice"
    ).value =
        product.price ?? "";


    document.getElementById(
        "productStock"
    ).value =
        product.stock_quantity ?? 0;


    document.getElementById(
        "productLowStock"
    ).value =
        product.low_stock_threshold ?? 5;


    document.getElementById(
        "productUnit"
    ).value =
        product.unit || "piece";


    document.getElementById(
        "productStatus"
    ).value =
        product.status || "ACTIVE";


    const title =
        modal.querySelector(
            ".product-modal-header h2"
        );


    const description =
        modal.querySelector(
            ".product-modal-header p"
        );


    const saveButton =
        document.getElementById(
            "saveProductButton"
        );


    if (title) {

        title.textContent =
            "Edit Product";

    }


    if (description) {

        description.textContent =
            "Update your product details.";

    }


    if (saveButton) {

        saveButton.innerHTML =
            '<i class="fa-solid fa-pen"></i> Update Product';

    }


    hideProductFormError();


    modal.classList.add(
        "show"
    );


    const nameInput =
        document.getElementById(
            "productName"
        );


    if (nameInput) {

        setTimeout(
            () => nameInput.focus(),
            100
        );

    }

}


/* =========================================
   DELETE PRODUCT
========================================= */

async function deleteProduct(
    productId
) {

    const product =
        allProducts.find(
            item =>
                Number(item.id) ===
                Number(productId)
        );


    const productName =
        product?.name ||
        "this product";


    if (
        !confirm(
            `Are you sure you want to delete ${productName}?`
        )
    ) {

        return;

    }


    const token =
        localStorage.getItem(
            "access_token"
        );


    if (!token) {

        window.location.href =
            "login.html";

        return;

    }


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/products/${productId}`,
                {
                    method:
                        "DELETE",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    }
                }
            );


        if (
            response.status === 401
        ) {

            logoutUser();

            return;

        }


        const responseData =
            await response
                .json()
                .catch(
                    () => ({})
                );


        if (!response.ok) {

            let message =
                "Could not delete product.";


            if (
                responseData.detail
            ) {

                message =
                    Array.isArray(
                        responseData.detail
                    )

                        ? responseData.detail
                            .map(
                                error =>
                                    error.msg ||
                                    "Invalid value"
                            )
                            .join(", ")

                        : responseData.detail;

            }


            throw new Error(
                message
            );

        }


        await loadProducts(
            token
        );


        showMessage(
            "Product deleted successfully.",
            "success"
        );


    } catch (error) {

        console.error(
            "Could not delete product:",
            error
        );


        showMessage(
            error.message ||
            "Could not delete product.",
            "error"
        );

    }

}


/* =========================================
   FORM ERROR
========================================= */

function showProductFormError(
    message
) {

    const element =
        document.getElementById(
            "productFormError"
        );


    if (!element) {
        return;
    }


    element.textContent =
        message;


    element.style.display =
        "block";

}


function hideProductFormError() {

    const element =
        document.getElementById(
            "productFormError"
        );


    if (!element) {
        return;
    }


    element.textContent =
        "";


    element.style.display =
        "none";

}


/* =========================================
   MESSAGE
========================================= */

function showMessage(
    message,
    type
) {

    const element =
        document.getElementById(
            "productsMessage"
        );


    if (!element) {
        return;
    }


    element.textContent =
        message;


    element.style.display =
        "block";


    if (type === "success") {

        element.style.background =
            "#ecfdf5";

        element.style.color =
            "#047857";

    } else {

        element.style.background =
            "#fff1f2";

        element.style.color =
            "#be123c";

    }


    clearTimeout(
        showMessage.timeout
    );


    showMessage.timeout =
        setTimeout(
            () => {

                element.style.display =
                    "none";

            },
            3500
        );

}


/* =========================================
   MOBILE SIDEBAR
========================================= */

function initializeMobileSidebar() {

    const mobileMenu =
        document.getElementById(
            "mobileMenu"
        );


    const sidebar =
        document.querySelector(
            ".sidebar"
        );


    if (
        !mobileMenu ||
        !sidebar
    ) {

        return;

    }


    mobileMenu.addEventListener(
        "click",
        () => {

            sidebar.classList.toggle(
                "open"
            );

        }
    );


    document.addEventListener(
        "click",
        event => {

            if (
                window.innerWidth >
                768
            ) {

                return;

            }


            if (

                sidebar.classList.contains(
                    "open"
                ) &&

                !sidebar.contains(
                    event.target
                ) &&

                !mobileMenu.contains(
                    event.target
                )

            ) {

                sidebar.classList.remove(
                    "open"
                );

            }

        }
    );

}


/* =========================================
   LOGOUT
========================================= */

function initializeLogout() {

    const logoutButton =
        document.querySelector(
            ".logout"
        );


    if (!logoutButton) {
        return;
    }


    logoutButton.addEventListener(
        "click",
        event => {

            event.preventDefault();

            logoutUser();

        }
    );

}


function logoutUser() {

    localStorage.removeItem(
        "access_token"
    );


    localStorage.removeItem(
        "refresh_token"
    );


    localStorage.removeItem(
        "current_user"
    );


    window.location.href =
        "login.html";

}


/* =========================================
   FORMAT NUMBER
========================================= */

function formatNumber(value) {

    return Number(
        value || 0
    ).toLocaleString(
        "en-IN"
    );

}


/* =========================================
   FORMAT CURRENCY
========================================= */

function formatCurrency(value) {

    return Number(
        value || 0
    ).toLocaleString(
        "en-IN",
        {
            style:
                "currency",

            currency:
                "INR",

            maximumFractionDigits:
                2
        }
    );

}


/* =========================================
   HTML ESCAPE
========================================= */

function escapeHtml(value) {

    return String(value)

        .replace(
            /&/g,
            "&amp;"
        )

        .replace(
            /</g,
            "&lt;"
        )

        .replace(
            />/g,
            "&gt;"
        )

        .replace(
            /"/g,
            "&quot;"
        )

        .replace(
            /'/g,
            "&#039;"
        );

}