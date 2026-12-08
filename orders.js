/* =========================================
   MAHILA UDYAM SETU
   ORDERS JAVASCRIPT
========================================= */

const API_BASE_URL =
    "http://127.0.0.1:8000/api/v1";


let allOrders = [];
let allCustomers = [];
let allProducts = [];


/* =========================================
   INITIALIZE
========================================= */

document.addEventListener(
    "DOMContentLoaded",
    initializeOrders
);


async function initializeOrders() {

    const token =
        localStorage.getItem("access_token");


    if (!token) {

        window.location.href =
            "login.html";

        return;

    }


    initializeLogout();

    initializeSearch();

    initializeModals();

    initializeCreateOrder();

    await loadInitialData(token);

}


/* =========================================
   LOAD DATA
========================================= */

async function loadInitialData(token) {

    try {

        const [
            ordersResponse,
            customersResponse,
            productsResponse
        ] = await Promise.all([

            fetch(
                `${API_BASE_URL}/orders`, {
                    headers: {
                        "Authorization": `Bearer ${token}`
                    }
                }
            ),

            fetch(
                `${API_BASE_URL}/customers`, {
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
            ordersResponse.status === 401 ||
            customersResponse.status === 401 ||
            productsResponse.status === 401
        ) {

            logoutUser();

            return;

        }


        if (!ordersResponse.ok ||
            !customersResponse.ok ||
            !productsResponse.ok
        ) {

            throw new Error(
                "Unable to load order data."
            );

        }


        allOrders =
            await ordersResponse.json();

        allCustomers =
            await customersResponse.json();

        allProducts =
            await productsResponse.json();


        renderOrders(allOrders);

        populateCustomerSelect();

        updateProductOptions();


    } catch (error) {

        console.error(error);

        showMessage(
            "Unable to load orders.",
            "error"
        );

    }

}


/* =========================================
   RENDER ORDERS
========================================= */

function renderOrders(orders) {

    const tableBody =
        document.getElementById(
            "ordersTableBody"
        );

    const empty =
        document.getElementById(
            "ordersEmpty"
        );


    updateStatistics(orders);


    if (!orders.length) {

        tableBody.innerHTML = "";

        empty.style.display = "block";

        return;

    }


    empty.style.display = "none";


    tableBody.innerHTML =
        orders.map(order => {

                const customer =
                    allCustomers.find(
                        c =>
                        Number(c.id) ===
                        Number(order.customer_id)
                    );


                const customerName =
                    customer ?
                    customer.name :
                    `Customer #${order.customer_id}`;


                const itemCount =
                    (order.items || [])
                    .reduce(
                        (sum, item) =>
                        sum +
                        Number(item.quantity || 0),
                        0
                    );


                const status =
                    String(
                        order.status || "PENDING"
                    ).toUpperCase();


                const statusClass =
                    `status-${status.toLowerCase()}`;


                return `

                <tr>

                    <td>

                        <div class="order-number">

                            ${escapeHtml(
                                order.order_number
                            )}

                        </div>

                    </td>


                    <td>

                        <div class="order-customer">

                            ${escapeHtml(
                                customerName
                            )}

                        </div>

                    </td>


                    <td>

                        <div class="order-date">

                            ${formatDate(
                                order.created_at
                            )}

                        </div>

                    </td>


                    <td>

                        ${itemCount}

                    </td>


                    <td>

                        <div class="order-amount">

                            ${formatCurrency(
                                order.total_amount
                            )}

                        </div>

                    </td>


                    <td>

                        <select
                            class="status-select ${statusClass}"
                            onchange="changeOrderStatus(
                                ${order.id},
                                this.value
                            )"
                        >

                            ${createStatusOptions(
                                status
                            )}

                        </select>

                    </td>


                    <td>

                        <div class="action-buttons">

                            <button
                                class="action-btn view-btn"
                                onclick="viewOrder(
                                    ${order.id}
                                )"
                                title="View Order"
                            >

                                <i class="fa-solid fa-eye"></i>

                            </button>


                            ${
                                status !== "CANCELLED"
                                    ? `

                                    <button
                                        class="action-btn cancel-btn"
                                        onclick="cancelOrder(
                                            ${order.id}
                                        )"
                                        title="Cancel Order"
                                    >

                                        <i class="fa-solid fa-xmark"></i>

                                    </button>

                                    `
                                    : ""
                            }

                        </div>

                    </td>

                </tr>

            `;

        }).join("");

}


/* =========================================
   STATISTICS
========================================= */

function updateStatistics(orders) {

    document.getElementById(
        "orderCount"
    ).textContent =
        `${orders.length} ${
            orders.length === 1
                ? "order"
                : "orders"
        }`;


    document.getElementById(
        "totalOrders"
    ).textContent =
        orders.length;


    document.getElementById(
        "pendingOrders"
    ).textContent =
        orders.filter(
            o => o.status === "PENDING"
        ).length;


    document.getElementById(
        "processingOrders"
    ).textContent =
        orders.filter(
            o => o.status === "PROCESSING"
        ).length;


    document.getElementById(
        "completedOrders"
    ).textContent =
        orders.filter(
            o => o.status === "COMPLETED"
        ).length;

}


/* =========================================
   SEARCH + FILTER
========================================= */

function initializeSearch() {

    const search =
        document.getElementById(
            "orderSearch"
        );

    const filter =
        document.getElementById(
            "statusFilter"
        );


    search.addEventListener(
        "input",
        filterOrders
    );


    filter.addEventListener(
        "change",
        filterOrders
    );

}


function filterOrders() {

    const search =
        document.getElementById(
            "orderSearch"
        )
        .value
        .toLowerCase()
        .trim();


    const status =
        document.getElementById(
            "statusFilter"
        )
        .value;


    const filtered =
        allOrders.filter(order => {

            const customer =
                allCustomers.find(
                    c =>
                        Number(c.id) ===
                        Number(order.customer_id)
                );


            const customerName =
                customer
                    ? customer.name.toLowerCase()
                    : "";


            const matchesSearch =
                order.order_number
                    .toLowerCase()
                    .includes(search)
                ||
                customerName.includes(search);


            const matchesStatus =
                status === "ALL"
                ||
                order.status === status;


            return (
                matchesSearch &&
                matchesStatus
            );

        });


    renderOrders(filtered);

}


/* =========================================
   CUSTOMER SELECT
========================================= */

function populateCustomerSelect() {

    const select =
        document.getElementById(
            "customerSelect"
        );


    select.innerHTML = `

        <option value="">
            Select customer
        </option>

        ${
            allCustomers
                .filter(
                    customer =>
                        String(
                            customer.status
                        ).toUpperCase()
                        !== "INACTIVE"
                )
                .map(customer => `

                    <option value="${customer.id}">

                        ${escapeHtml(
                            customer.name
                        )}

                    </option>

                `)
                .join("")
        }

    `;

}


/* =========================================
   CREATE ORDER
========================================= */

function initializeCreateOrder() {

    document
        .getElementById("addOrderBtn")
        .addEventListener(
            "click",
            openOrderModal
        );


    document
        .getElementById("emptyAddOrderBtn")
        .addEventListener(
            "click",
            openOrderModal
        );


    document
        .getElementById("addOrderItemBtn")
        .addEventListener(
            "click",
            addOrderItem
        );


    document
        .getElementById("taxAmount")
        .addEventListener(
            "input",
            calculateOrderTotal
        );


    document
        .getElementById("discountAmount")
        .addEventListener(
            "input",
            calculateOrderTotal
        );


    document
        .getElementById("orderForm")
        .addEventListener(
            "submit",
            submitOrder
        );


    addOrderItem();

}


/* =========================================
   ADD ORDER ITEM
========================================= */

function addOrderItem() {

    const container =
        document.getElementById(
            "orderItems"
        );


    const row =
        document.createElement("div");


    row.className =
        "order-item-row";


    row.innerHTML = `

        <select class="product-select">

            <option value="">
                Select product
            </option>

            ${
                getActiveProductsOptions()
            }

        </select>


        <input
            type="number"
            class="quantity-input"
            min="1"
            value="1"
        >


        <div class="item-price">

            ₹0.00

        </div>


        <button
            type="button"
            class="remove-item"
            title="Remove"
        >

            <i class="fa-solid fa-trash"></i>

        </button>

    `;


    container.appendChild(row);


    const productSelect =
        row.querySelector(
            ".product-select"
        );


    const quantityInput =
        row.querySelector(
            ".quantity-input"
        );


    productSelect.addEventListener(
        "change",
        () => {

            updateItemPrice(row);

            calculateOrderTotal();

        }
    );


    quantityInput.addEventListener(
        "input",
        calculateOrderTotal
    );


    row.querySelector(
        ".remove-item"
    ).addEventListener(
        "click",
        () => {

            row.remove();

            calculateOrderTotal();

        }
    );


    calculateOrderTotal();

}


/* =========================================
   PRODUCT OPTIONS
========================================= */

function getActiveProductsOptions() {

    return allProducts

        .filter(
            product =>
                String(
                    product.status
                ).toUpperCase()
                === "ACTIVE"
                &&
                Number(
                    product.stock_quantity
                ) > 0
        )

        .map(product => `

            <option
                value="${product.id}"
                data-price="${product.price}"
            >

                ${escapeHtml(product.name)}
                —
                ₹${Number(
                    product.price
                ).toFixed(2)}
                —
                ${product.stock_quantity} in stock

            </option>

        `)

        .join("");

}


function updateProductOptions() {

    document
        .querySelectorAll(
            ".product-select"
        )
        .forEach(select => {

            const currentValue =
                select.value;


            select.innerHTML = `

                <option value="">
                    Select product
                </option>

                ${getActiveProductsOptions()}

            `;


            select.value =
                currentValue;

        });

}


/* =========================================
   ITEM PRICE
========================================= */

function updateItemPrice(row) {

    const select =
        row.querySelector(
            ".product-select"
        );


    const quantity =
        Number(
            row.querySelector(
                ".quantity-input"
            ).value || 0
        );


    const product =
        allProducts.find(
            p =>
                Number(p.id) ===
                Number(select.value)
        );


    const price =
        product
            ? Number(product.price)
            : 0;


    row.querySelector(
        ".item-price"
    ).textContent =
        formatCurrency(
            price * quantity
        );

}


/* =========================================
   CALCULATE TOTAL
========================================= */

function calculateOrderTotal() {

    let subtotal = 0;


    document
        .querySelectorAll(
            ".order-item-row"
        )
        .forEach(row => {

            const productId =
                row.querySelector(
                    ".product-select"
                ).value;


            const quantity =
                Number(
                    row.querySelector(
                        ".quantity-input"
                    ).value || 0
                );


            const product =
                allProducts.find(
                    p =>
                        Number(p.id) ===
                        Number(productId)
                );


            if (product) {

                subtotal +=
                    Number(product.price) *
                    quantity;

                updateItemPrice(row);

            }

        });


    const tax =
        Number(
            document.getElementById(
                "taxAmount"
            ).value || 0
        );


    const discount =
        Number(
            document.getElementById(
                "discountAmount"
            ).value || 0
        );


    const total =
        Math.max(
            0,
            subtotal + tax - discount
        );


    document.getElementById(
        "orderTotal"
    ).textContent =
        formatCurrency(total);

}


/* =========================================
   SUBMIT ORDER
========================================= */

async function submitOrder(event) {

    event.preventDefault();


    const token =
        localStorage.getItem(
            "access_token"
        );


    const customerId =
        Number(
            document.getElementById(
                "customerSelect"
            ).value
        );


    if (!customerId) {

        showMessage(
            "Please select a customer.",
            "error"
        );

        return;

    }


    const rows =
        Array.from(
            document.querySelectorAll(
                ".order-item-row"
            )
        );


    const items = [];


    for (const row of rows) {

        const productId =
            Number(
                row.querySelector(
                    ".product-select"
                ).value
            );


        const quantity =
            Number(
                row.querySelector(
                    ".quantity-input"
                ).value
            );


        if (!productId || quantity < 1) {

            showMessage(
                "Please select a product and valid quantity.",
                "error"
            );

            return;

        }


        const product =
            allProducts.find(
                p =>
                    Number(p.id) ===
                    productId
            );


        if (
            product &&
            quantity >
            Number(product.stock_quantity)
        ) {

            showMessage(
                `Insufficient stock for ${product.name}.`,
                "error"
            );

            return;

        }


        items.push({

            product_id:
                productId,

            quantity:
                quantity

        });

    }


    if (!items.length) {

        showMessage(
            "Please add at least one product.",
            "error"
        );

        return;

    }


    const payload = {

        customer_id:
            customerId,

        items:
            items,

        tax_amount:
            Number(
                document.getElementById(
                    "taxAmount"
                ).value || 0
            ),

        discount_amount:
            Number(
                document.getElementById(
                    "discountAmount"
                ).value || 0
            ),

        notes:
            document.getElementById(
                "orderNotes"
            ).value.trim() || null

    };


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/orders`,
                {

                    method: "POST",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    },

                    body:
                        JSON.stringify(
                            payload
                        )

                }
            );


        const data =
            await response.json();


        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Unable to create order."
            );

        }


        closeOrderModal();


        showMessage(
            "Order created successfully.",
            "success"
        );


        await loadInitialData(token);


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to create order.",
            "error"
        );

    }

}


/* =========================================
   CHANGE STATUS
========================================= */

async function changeOrderStatus(
    orderId,
    newStatus
) {

    const token =
        localStorage.getItem(
            "access_token"
        );


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/orders/${orderId}/status`,
                {

                    method: "PUT",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    },

                    body:
                        JSON.stringify({
                            status:
                                newStatus
                        })

                }
            );


        const data =
            await response.json();


        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Unable to update order."
            );

        }


        showMessage(
            "Order status updated successfully.",
            "success"
        );


        await loadInitialData(token);


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to update order.",
            "error"
        );


        await loadInitialData(token);

    }

}


/* =========================================
   CANCEL ORDER
========================================= */

async function cancelOrder(orderId) {

    const confirmed =
        confirm(
            "Are you sure you want to cancel this order?"
        );


    if (!confirmed) {

        return;

    }


    const token =
        localStorage.getItem(
            "access_token"
        );


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/orders/${orderId}`,
                {

                    method: "DELETE",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`

                    }

                }
            );


        const data =
            await response.json();


        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Unable to cancel order."
            );

        }


        showMessage(
            "Order cancelled successfully.",
            "success"
        );


        await loadInitialData(token);


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to cancel order.",
            "error"
        );

    }

}


/* =========================================
   VIEW ORDER
========================================= */

function viewOrder(orderId) {

    const order =
        allOrders.find(
            o =>
                Number(o.id) ===
                Number(orderId)
        );


    if (!order) {

        return;

    }


    const customer =
        allCustomers.find(
            c =>
                Number(c.id) ===
                Number(order.customer_id)
        );


    document.getElementById(
        "detailsOrderNumber"
    ).textContent =
        order.order_number;


    document.getElementById(
        "detailsCustomer"
    ).textContent =
        customer
            ? customer.name
            : `Customer #${order.customer_id}`;


    const content =
        document.getElementById(
            "orderDetailsContent"
        );


    const itemRows =
        (order.items || [])
            .map(item => {

                const product =
                    allProducts.find(
                        p =>
                            Number(p.id) ===
                            Number(item.product_id)
                    );


                return `

                    <tr>

                        <td>
                            ${
                                product
                                    ? escapeHtml(
                                        product.name
                                      )
                                    : `Product #${item.product_id}`
                            }
                        </td>

                        <td>
                            ${item.quantity}
                        </td>

                        <td>
                            ${formatCurrency(
                                item.unit_price
                            )}
                        </td>

                        <td>
                            ${formatCurrency(
                                item.total_price
                            )}
                        </td>

                    </tr>

                `;

            })
            .join("");


    content.innerHTML = `

        <div class="details-grid">

            <div class="detail-box">

                <span>
                    Customer
                </span>

                <strong>
                    ${
                        customer
                            ? escapeHtml(
                                customer.name
                              )
                            : `Customer #${order.customer_id}`
                    }
                </strong>

            </div>


            <div class="detail-box">

                <span>
                    Date
                </span>

                <strong>
                    ${formatDate(
                        order.created_at
                    )}
                </strong>

            </div>


            <div class="detail-box">

                <span>
                    Status
                </span>

                <strong>
                    ${order.status}
                </strong>

            </div>

        </div>


        <table class="detail-items">

            <thead>

                <tr>

                    <th>
                        Product
                    </th>

                    <th>
                        Qty
                    </th>

                    <th>
                        Unit Price
                    </th>

                    <th>
                        Total
                    </th>

                </tr>

            </thead>


            <tbody>

                ${itemRows}

            </tbody>

        </table>


        <div class="detail-total">

            Subtotal:
            ${formatCurrency(
                order.subtotal
            )}

            <br>

            Tax:
            ${formatCurrency(
                order.tax_amount
            )}

            <br>

            Discount:
            ${formatCurrency(
                order.discount_amount
            )}

            <br><br>

            Total:
            ${formatCurrency(
                order.total_amount
            )}

        </div>

    `;


    document.getElementById(
        "detailsModal"
    ).classList.add("show");

}


/* =========================================
   MODALS
========================================= */

function initializeModals() {

    document
        .getElementById(
            "closeOrderModal"
        )
        .addEventListener(
            "click",
            closeOrderModal
        );


    document
        .getElementById(
            "cancelOrderModal"
        )
        .addEventListener(
            "click",
            closeOrderModal
        );


    document
        .getElementById(
            "closeDetailsModal"
        )
        .addEventListener(
            "click",
            () => {

                document
                    .getElementById(
                        "detailsModal"
                    )
                    .classList.remove(
                        "show"
                    );

            }
        );

}


function openOrderModal() {

    document.getElementById(
        "orderForm"
    ).reset();


    document.getElementById(
        "orderItems"
    ).innerHTML = "";


    addOrderItem();


    populateCustomerSelect();


    document.getElementById(
        "orderModal"
    ).classList.add("show");


    calculateOrderTotal();

}


function closeOrderModal() {

    document.getElementById(
        "orderModal"
    ).classList.remove(
        "show"
    );

}


/* =========================================
   STATUS OPTIONS
========================================= */

function createStatusOptions(
    currentStatus
) {

    const statuses = [

        "PENDING",
        "CONFIRMED",
        "PROCESSING",
        "COMPLETED",
        "CANCELLED"

    ];


    return statuses
        .map(status => `

            <option
                value="${status}"
                ${
                    status === currentStatus
                        ? "selected"
                        : ""
                }
            >

                ${status}

            </option>

        `)
        .join("");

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
            "ordersMessage"
        );


    element.textContent =
        message;


    element.className =
        `orders-message ${type}`;


    setTimeout(
        () => {

            element.className =
                "orders-message";

        },
        4000
    );

}


/* =========================================
   LOGOUT
========================================= */

function initializeLogout() {

    document
        .querySelectorAll(
            ".logout"
        )
        .forEach(button => {

            button.addEventListener(
                "click",
                event => {

                    event.preventDefault();

                    logoutUser();

                }
            );

        });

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
   HELPERS
========================================= */

function formatCurrency(value) {

    return Number(
        value || 0
    ).toLocaleString(
        "en-IN",
        {
            style: "currency",
            currency: "INR"
        }
    );

}


function formatDate(value) {

    if (!value) {

        return "-";

    }


    return new Date(
        value
    ).toLocaleDateString(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric"
        }
    );

}


function escapeHtml(value) {

    return String(
        value ?? ""
    )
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