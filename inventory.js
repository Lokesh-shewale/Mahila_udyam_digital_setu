/* =========================================
   MAHILA UDYAM SETU
   INVENTORY JAVASCRIPT
========================================= */

const API_BASE_URL =
    "http://127.0.0.1:8000/api/v1";


let inventoryData = [];
let productData = [];

let currentAction = "STOCK_IN";


/* =========================================
   INITIALIZE
========================================= */

document.addEventListener(
    "DOMContentLoaded",
    initializeInventory
);


async function initializeInventory() {

    const token =
        localStorage.getItem("access_token");


    if (!token) {

        window.location.href =
            "login.html";

        return;

    }


    initializeSidebar();

    initializeSearch();

    initializeFilters();

    initializeModals();

    await loadInventory(token);

}


/* =========================================
   SIDEBAR / LOGOUT
========================================= */

function initializeSidebar() {

    const logoutBtn =
        document.getElementById("logoutBtn");


    if (logoutBtn) {

        logoutBtn.addEventListener(
            "click",
            function(event) {

                event.preventDefault();

                logoutUser();

            }
        );

    }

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
   LOAD INVENTORY
========================================= */

async function loadInventory(token) {

    try {

        const [
            stockResponse,
            productsResponse
        ] = await Promise.all([

            fetch(
                `${API_BASE_URL}/inventory/current`, {
                    headers: {
                        "Authorization": `Bearer ${token}`
                    }
                }
            ),

            fetch(
                `${API_BASE_URL}/products`, {
                    headers: {
                        "Authorization": `Bearer ${token}`
                    }
                }
            )

        ]);


        if (
            stockResponse.status === 401 ||
            productsResponse.status === 401
        ) {

            logoutUser();

            return;

        }


        if (!stockResponse.ok ||
            !productsResponse.ok
        ) {

            throw new Error(
                "Unable to load inventory."
            );

        }


        inventoryData =
            await stockResponse.json();


        productData =
            await productsResponse.json();


        renderInventory(
            inventoryData
        );


        populateProductSelect();


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to load inventory.",
            "error"
        );

    }

}


/* =========================================
   RENDER INVENTORY
========================================= */

function renderInventory(data) {

    const tableBody =
        document.getElementById(
            "inventoryTableBody"
        );

    const empty =
        document.getElementById(
            "inventoryEmpty"
        );


    updateStatistics(data);


    if (!data.length) {

        tableBody.innerHTML = "";

        empty.style.display = "block";

        return;

    }


    empty.style.display = "none";


    tableBody.innerHTML =
        data.map(item => {

            const status =
                String(
                    item.stock_status ||
                    "IN_STOCK"
                ).toUpperCase();


            let statusClass =
                "status-in-stock";


            let stockClass =
                "stock-good";


            let statusText =
                "IN STOCK";


            if (
                status ===
                "LOW_STOCK"
            ) {

                statusClass =
                    "status-low-stock";

                stockClass =
                    "stock-low";

                statusText =
                    "LOW STOCK";

            }


            if (
                status ===
                "OUT_OF_STOCK"
            ) {

                statusClass =
                    "status-out-of-stock";

                stockClass =
                    "stock-empty";

                statusText =
                    "OUT OF STOCK";

            }


            return `

                <tr>

                    <td>

                        <div class="product-name">
                            ${escapeHtml(
                                item.product_name
                            )}
                        </div>

                    </td>


                    <td>

                        <span class="product-sku">
                            ${escapeHtml(
                                item.sku ||
                                "-"
                            )}
                        </span>

                    </td>


                    <td>

                        <span class="current-stock ${stockClass}">

                            ${item.current_stock}

                        </span>

                    </td>


                    <td>

                        ${item.low_stock_threshold}

                    </td>


                    <td>

                        <span class="inventory-status ${statusClass}">

                            ${statusText}

                        </span>

                    </td>


                    <td>

                        <button
                            class="history-btn"
                            title="View History"
                            onclick="openHistory(${item.product_id}, '${escapeAttribute(item.product_name)}')">

                            <i class="fa-solid fa-clock-rotate-left"></i>

                        </button>

                    </td>

                </tr>

            `;

        }).join("");

}


/* =========================================
   STATISTICS
========================================= */

function updateStatistics(data) {

    const total =
        data.length;


    const inStock =
        data.filter(
            item =>
            item.stock_status ===
            "IN_STOCK"
        ).length;


    const lowStock =
        data.filter(
            item =>
            item.stock_status ===
            "LOW_STOCK"
        ).length;


    const outOfStock =
        data.filter(
            item =>
            item.stock_status ===
            "OUT_OF_STOCK"
        ).length;


    document.getElementById(
        "totalProducts"
    ).textContent = total;


    document.getElementById(
        "inStockProducts"
    ).textContent = inStock;


    document.getElementById(
        "lowStockProducts"
    ).textContent = lowStock;


    document.getElementById(
        "outOfStockProducts"
    ).textContent = outOfStock;


    document.getElementById(
            "inventoryCount"
        ).textContent =
        `${total} product${total === 1 ? "" : "s"}`;

}


/* =========================================
   PRODUCT SELECT
========================================= */

function populateProductSelect() {

    const select =
        document.getElementById(
            "stockProduct"
        );


    select.innerHTML = `

        <option value="">
            Select product
        </option>

    `;


    productData.forEach(product => {

                select.innerHTML += `

            <option value="${product.id}">

                ${escapeHtml(product.name)}
                ${product.sku ? ` - ${escapeHtml(product.sku)}` : ""}

            </option>

        `;

    });

}


/* =========================================
   SEARCH
========================================= */

function initializeSearch() {

    const search =
        document.getElementById(
            "inventorySearch"
        );


    search.addEventListener(
        "input",
        applyFilters
    );

}


function initializeFilters() {

    const filter =
        document.getElementById(
            "inventoryStatusFilter"
        );


    filter.addEventListener(
        "change",
        applyFilters
    );

}


function applyFilters() {

    const search =
        document.getElementById(
            "inventorySearch"
        ).value
        .trim()
        .toLowerCase();


    const status =
        document.getElementById(
            "inventoryStatusFilter"
        ).value;


    const filtered =
        inventoryData.filter(item => {

            const matchesSearch =
                !search ||
                item.product_name
                    .toLowerCase()
                    .includes(search) ||
                String(
                    item.sku || ""
                )
                    .toLowerCase()
                    .includes(search);


            const matchesStatus =
                status === "ALL" ||
                item.stock_status ===
                    status;


            return (
                matchesSearch &&
                matchesStatus
            );

        });


    renderInventory(
        filtered
    );

}


/* =========================================
   MODALS
========================================= */

function initializeModals() {

    const stockModal =
        document.getElementById(
            "stockModal"
        );


    const historyModal =
        document.getElementById(
            "historyModal"
        );


    document.getElementById(
        "stockInBtn"
    ).addEventListener(
        "click",
        () => openStockModal("STOCK_IN")
    );


    document.getElementById(
        "stockOutBtn"
    ).addEventListener(
        "click",
        () => openStockModal("STOCK_OUT")
    );


    document.getElementById(
        "adjustBtn"
    ).addEventListener(
        "click",
        () => openStockModal("ADJUSTMENT")
    );


    document.getElementById(
        "modalClose"
    ).addEventListener(
        "click",
        closeStockModal
    );


    document.getElementById(
        "modalCancel"
    ).addEventListener(
        "click",
        closeStockModal
    );


    document.getElementById(
        "historyClose"
    ).addEventListener(
        "click",
        closeHistoryModal
    );


    stockModal.addEventListener(
        "click",
        function (event) {

            if (
                event.target ===
                stockModal
            ) {

                closeStockModal();

            }

        }
    );


    historyModal.addEventListener(
        "click",
        function (event) {

            if (
                event.target ===
                historyModal
            ) {

                closeHistoryModal();

            }

        }
    );


    document.getElementById(
        "stockForm"
    ).addEventListener(
        "submit",
        handleStockSubmit
    );

}


/* =========================================
   OPEN STOCK MODAL
========================================= */

function openStockModal(action) {

    currentAction =
        action;


    const modal =
        document.getElementById(
            "stockModal"
        );


    const title =
        document.getElementById(
            "modalTitle"
        );


    const description =
        document.getElementById(
            "modalDescription"
        );


    const quantityGroup =
        document.getElementById(
            "quantityGroup"
        );


    const newStockGroup =
        document.getElementById(
            "newStockGroup"
        );


    const quantity =
        document.getElementById(
            "stockQuantity"
        );


    const newStock =
        document.getElementById(
            "newStock"
        );


    if (
        action ===
        "STOCK_IN"
    ) {

        title.textContent =
            "Stock In";

        description.textContent =
            "Add stock to a product.";

        quantityGroup.style.display =
            "block";

        newStockGroup.style.display =
            "none";

        quantity.required =
            true;

        newStock.required =
            false;

    }


    if (
        action ===
        "STOCK_OUT"
    ) {

        title.textContent =
            "Stock Out";

        description.textContent =
            "Remove stock from a product.";

        quantityGroup.style.display =
            "block";

        newStockGroup.style.display =
            "none";

        quantity.required =
            true;

        newStock.required =
            false;

    }


    if (
        action ===
        "ADJUSTMENT"
    ) {

        title.textContent =
            "Adjust Stock";

        description.textContent =
            "Set the exact stock quantity.";

        quantityGroup.style.display =
            "none";

        newStockGroup.style.display =
            "block";

        quantity.required =
            false;

        newStock.required =
            true;

    }


    document.getElementById(
        "stockForm"
    ).reset();


    modal.classList.add(
        "show"
    );

}


/* =========================================
   CLOSE STOCK MODAL
========================================= */

function closeStockModal() {

    document.getElementById(
        "stockModal"
    ).classList.remove(
        "show"
    );

}


/* =========================================
   SUBMIT STOCK ACTION
========================================= */

async function handleStockSubmit(event) {

    event.preventDefault();


    const token =
        localStorage.getItem(
            "access_token"
        );


    const productId =
        document.getElementById(
            "stockProduct"
        ).value;


    const reason =
        document.getElementById(
            "stockReason"
        ).value.trim();


    if (!productId) {

        showMessage(
            "Please select a product.",
            "error"
        );

        return;

    }


    let endpoint = "";
    let body = {};


    if (
        currentAction ===
        "STOCK_IN"
    ) {

        const quantity =
            Number(
                document.getElementById(
                    "stockQuantity"
                ).value
            );


        if (
            !quantity ||
            quantity <= 0
        ) {

            showMessage(
                "Please enter a valid quantity.",
                "error"
            );

            return;

        }


        endpoint =
            "/inventory/stock-in";


        body = {

            product_id:
                Number(productId),

            quantity:
                quantity,

            reason:
                reason || null

        };

    }


    if (
        currentAction ===
        "STOCK_OUT"
    ) {

        const quantity =
            Number(
                document.getElementById(
                    "stockQuantity"
                ).value
            );


        if (
            !quantity ||
            quantity <= 0
        ) {

            showMessage(
                "Please enter a valid quantity.",
                "error"
            );

            return;

        }


        endpoint =
            "/inventory/stock-out";


        body = {

            product_id:
                Number(productId),

            quantity:
                quantity,

            reason:
                reason || null

        };

    }


    if (
        currentAction ===
        "ADJUSTMENT"
    ) {

        const newStock =
            Number(
                document.getElementById(
                    "newStock"
                ).value
            );


        if (
            Number.isNaN(newStock) ||
            newStock < 0
        ) {

            showMessage(
                "Please enter a valid stock value.",
                "error"
            );

            return;

        }


        if (!reason) {

            showMessage(
                "Please enter a reason for stock adjustment.",
                "error"
            );

            return;

        }


        endpoint =
            "/inventory/adjust";


        body = {

            product_id:
                Number(productId),

            new_stock:
                newStock,

            reason:
                reason

        };

    }


    try {

        const response =
            await fetch(
                `${API_BASE_URL}${endpoint}`,
                {

                    method: "POST",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    },

                    body:
                        JSON.stringify(body)

                }
            );


        if (
            response.status ===
            401
        ) {

            logoutUser();

            return;

        }


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Unable to update stock."
            );

        }


        closeStockModal();


        showMessage(
            getSuccessMessage(),
            "success"
        );


        await loadInventory(
            token
        );


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to update stock.",
            "error"
        );

    }

}


/* =========================================
   SUCCESS MESSAGE
========================================= */

function getSuccessMessage() {

    if (
        currentAction ===
        "STOCK_IN"
    ) {

        return "Stock added successfully.";

    }


    if (
        currentAction ===
        "STOCK_OUT"
    ) {

        return "Stock removed successfully.";

    }


    return "Stock adjusted successfully.";

}


/* =========================================
   HISTORY
========================================= */

async function openHistory(
    productId,
    productName
) {

    const token =
        localStorage.getItem(
            "access_token"
        );


    const modal =
        document.getElementById(
            "historyModal"
        );


    const content =
        document.getElementById(
            "historyContent"
        );


    document.getElementById(
        "historyProductName"
    ).textContent =
        productName;


    content.innerHTML = `

        <div class="history-loading">
            Loading history...
        </div>

    `;


    modal.classList.add(
        "show"
    );


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/inventory/history/${productId}`,
                {

                    headers: {

                        "Authorization":
                            `Bearer ${token}`

                    }

                }
            );


        if (
            response.status ===
            401
        ) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                "Unable to load inventory history."
            );

        }


        const history =
            await response.json();


        if (!history.length) {

            content.innerHTML = `

                <div class="inventory-empty"
                     style="display:block;">

                    <div class="inventory-empty-icon">

                        <i class="fa-solid fa-clock-rotate-left"></i>

                    </div>

                    <h3>
                        No history yet
                    </h3>

                    <p>
                        No stock transactions have been recorded for this product.
                    </p>

                </div>

            `;

            return;

        }


        content.innerHTML =
            history.map(
                transaction => {

                    const type =
                        String(
                            transaction.transaction_type
                        ).toUpperCase();


                    let typeClass =
                        "history-adjust";


                    if (
                        type ===
                        "STOCK_IN"
                    ) {

                        typeClass =
                            "history-in";

                    }


                    if (
                        type ===
                        "STOCK_OUT"
                    ) {

                        typeClass =
                            "history-out";

                    }


                    const date =
                        formatDate(
                            transaction.created_at
                        );


                    return `

                        <div class="history-item">

                            <div class="history-top">

                                <span class="history-type ${typeClass}">

                                    ${formatTransactionType(type)}

                                </span>

                                <span class="history-date">

                                    ${date}

                                </span>

                            </div>


                            <div class="history-details">

                                Previous stock:
                                <span class="history-stock">
                                    ${transaction.previous_stock}
                                </span>

                                &nbsp; → &nbsp;

                                New stock:
                                <span class="history-stock">
                                    ${transaction.new_stock}
                                </span>

                                <br>

                                Quantity:
                                <strong>
                                    ${transaction.quantity}
                                </strong>

                                <br>

                                Reason:
                                ${escapeHtml(
                                    transaction.reason ||
                                    "No reason provided"
                                )}

                            </div>

                        </div>

                    `;

                }
            ).join("");


    } catch (error) {

        console.error(error);

        content.innerHTML = `

            <div class="inventory-message error">

                ${escapeHtml(
                    error.message ||
                    "Unable to load history."
                )}

            </div>

        `;

    }

}


/* =========================================
   CLOSE HISTORY
========================================= */

function closeHistoryModal() {

    document.getElementById(
        "historyModal"
    ).classList.remove(
        "show"
    );

}


/* =========================================
   HELPERS
========================================= */

function formatTransactionType(
    type
) {

    if (
        type ===
        "STOCK_IN"
    ) {

        return "STOCK IN";

    }


    if (
        type ===
        "STOCK_OUT"
    ) {

        return "STOCK OUT";

    }


    return "ADJUSTMENT";

}


function formatDate(
    value
) {

    if (!value) {

        return "-";

    }


    const date =
        new Date(value);


    return date.toLocaleString(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit"
        }
    );

}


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


function escapeAttribute(value) {

    return String(value)
        .replace(
            /'/g,
            "\\'"
        )
        .replace(
            /"/g,
            "&quot;"
        );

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
            "inventoryMessage"
        );


    element.textContent =
        message;


    element.className =
        `inventory-message ${type}`;


    element.style.display =
        "block";


    setTimeout(
        () => {

            element.style.display =
                "none";

        },
        4000
    );

}