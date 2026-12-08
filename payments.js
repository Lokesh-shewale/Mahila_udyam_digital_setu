/* =========================================
   MAHILA UDYAM SETU
   PAYMENTS JAVASCRIPT
========================================= */

const API_BASE_URL =
    "http://127.0.0.1:8000/api/v1";

/* =========================================
   UPI PAYMENT CONFIGURATION
========================================= */

/*
    Replace this with the UPI ID that should
    receive the customer payment.

    Example:
    9876543210@upi
*/


const BUSINESS_UPI_ID =
    "parthsingh1250@okaxis";

const BUSINESS_UPI_NAME =
    "Parth Singh";

let allPayments = [];
let allOrders = [];
let allCustomers = [];


/* =========================================
   INITIALIZE
========================================= */

document.addEventListener(
    "DOMContentLoaded",
    initializePayments
);


async function initializePayments() {

    const token =
        localStorage.getItem("access_token");


    if (!token) {

        window.location.href =
            "login.html";

        return;

    }


    initializeLogout();

    initializeSearch();

    initializeModal();

    await loadPaymentData(token);

}


/* =========================================
   LOAD DATA
========================================= */

async function loadPaymentData(token) {

    try {

        const [
            paymentsResponse,
            ordersResponse,
            customersResponse
        ] = await Promise.all([

            fetch(
                `${API_BASE_URL}/payments`, {
                    headers: {
                        "Authorization": `Bearer ${token}`
                    }
                }
            ),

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
            )

        ]);


        if (
            paymentsResponse.status === 401 ||
            ordersResponse.status === 401 ||
            customersResponse.status === 401
        ) {

            logoutUser();

            return;

        }


        if (!paymentsResponse.ok ||
            !ordersResponse.ok ||
            !customersResponse.ok
        ) {

            throw new Error(
                "Unable to load payment data."
            );

        }


        allPayments =
            await paymentsResponse.json();

        allOrders =
            await ordersResponse.json();

        allCustomers =
            await customersResponse.json();


        renderPayments(allPayments);

        populateOrderSelect();


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to load payments.",
            "error"
        );

    }

}


/* =========================================
   RENDER PAYMENTS
========================================= */

function renderPayments(payments) {

    const tableBody =
        document.getElementById(
            "paymentsTableBody"
        );

    const empty =
        document.getElementById(
            "paymentsEmpty"
        );


    updateStatistics(payments);


    if (!payments.length) {

        tableBody.innerHTML = "";

        empty.style.display = "block";

        return;

    }


    empty.style.display = "none";


    tableBody.innerHTML =
        payments.map(payment => {

                const order =
                    allOrders.find(
                        order =>
                        Number(order.id) ===
                        Number(payment.order_id)
                    );


                const customer =
                    order ?
                    allCustomers.find(
                        customer =>
                        Number(customer.id) ===
                        Number(order.customer_id)
                    ) :
                    null;


                const status =
                    String(
                        payment.payment_status ||
                        "PENDING"
                    ).toUpperCase();


                const statusClass =
                    `payment-status-${status.toLowerCase()}`;


                return `

                <tr>

                    <td>

                        <div class="payment-id">
                            #${payment.id}
                        </div>

                    </td>


                    <td>

                        <div class="order-number">

                            ${escapeHtml(
                                order
                                ? order.order_number
                                : `Order #${payment.order_id}`
                            )}

                        </div>

                    </td>


                    <td>

                        <div class="customer-name">

                            ${escapeHtml(
                                customer
                                ? customer.name
                                : "Unknown Customer"
                            )}

                        </div>

                    </td>


                    <td>

                        ${formatDate(
                            payment.created_at
                        )}

                    </td>


                    <td>

                        <div class="payment-amount">

                            ${formatCurrency(
                                payment.amount
                            )}

                        </div>

                    </td>


                    <td>

                        <div class="payment-method">

                            ${formatMethod(
                                payment.payment_method
                            )}

                        </div>

                    </td>


                    <td>

                        <select
                            class="payment-status-select ${statusClass}"
                            onchange="changePaymentStatus(
                                ${payment.id},
                                this.value
                            )"
                        >

                            ${createStatusOptions(
                                status
                            )}

                        </select>

                    </td>

                </tr>

            `;

        }).join("");

}


/* =========================================
   STATISTICS
========================================= */

function updateStatistics(payments) {

    const total =
        payments.length;


    const paid =
        payments.filter(
            payment =>
            String(
                payment.payment_status
            ).toUpperCase() === "PAID"
        ).length;


    const pending =
        payments.filter(
            payment =>
            String(
                payment.payment_status
            ).toUpperCase() === "PENDING"
        ).length;


    const failed =
        payments.filter(payment => {

            const status =
                String(
                    payment.payment_status
                ).toUpperCase();

            return (
                status === "FAILED" ||
                status === "REFUNDED"
            );

        }).length;


    document.getElementById(
        "totalPayments"
    ).textContent = total;


    document.getElementById(
        "paidPayments"
    ).textContent = paid;


    document.getElementById(
        "pendingPayments"
    ).textContent = pending;


    document.getElementById(
        "failedPayments"
    ).textContent = failed;


    document.getElementById(
        "paymentCount"
    ).textContent =
        `${total} payment${total === 1 ? "" : "s"}`;

}


/* =========================================
   STATUS OPTIONS
========================================= */

function createStatusOptions(currentStatus) {

    const statuses = [
        "PENDING",
        "PAID",
        "FAILED",
        "REFUNDED"
    ];


    return statuses.map(status => {

        return `
            <option
                value="${status}"
                ${status === currentStatus ? "selected" : ""}
            >
                ${status}
            </option>
        `;

    }).join("");

}


/* =========================================
   ORDER SELECT
========================================= */

function populateOrderSelect() {

    const select =
        document.getElementById(
            "paymentOrderSelect"
        );


    const existingPaymentOrderIds =
        new Set(
            allPayments.map(
                payment =>
                Number(payment.order_id)
            )
        );


    const availableOrders =
        allOrders.filter(order => {

            const status =
                String(
                    order.status || ""
                ).toUpperCase();


            return (
                status !== "CANCELLED" &&
                !existingPaymentOrderIds.has(
                    Number(order.id)
                )
            );

        });


    select.innerHTML = `
        <option value="">
            Select order
        </option>
    `;


    availableOrders.forEach(order => {

        const customer =
            allCustomers.find(
                customer =>
                Number(customer.id) ===
                Number(order.customer_id)
            );


        const customerName =
            customer
            ? customer.name
            : `Customer #${order.customer_id}`;


        const option =
            document.createElement("option");


        option.value =
            order.id;


        option.textContent =
            `${order.order_number} - ${customerName} - ${formatCurrency(order.total_amount)}`;


        select.appendChild(option);

    });


    if (!availableOrders.length) {

        const option =
            document.createElement("option");

        option.disabled = true;

        option.textContent =
            "No unpaid orders available";

        select.appendChild(option);

    }

}


/* =========================================
   CREATE PAYMENT
========================================= */

async function createPayment(event) {

    event.preventDefault();


    const token =
        localStorage.getItem(
            "access_token"
        );


    const orderId =
        document.getElementById(
            "paymentOrderSelect"
        ).value;


    const paymentMethod =
        document.getElementById(
            "paymentMethod"
        ).value;


    const transactionId =
        document.getElementById(
            "transactionId"
        ).value.trim();


    const notes =
        document.getElementById(
            "paymentNotes"
        ).value.trim();


    if (!orderId || !paymentMethod) {

    showMessage(
        "Please select an order and payment method.",
        "error"
    );

    return;

}


/* =========================================
   UPI PAYMENT VALIDATION
========================================= */

if (
    paymentMethod === "UPI" &&
    !transactionId
) {

    showMessage(
        "Please complete the UPI payment and enter the UTR / Transaction ID.",
        "error"
    );

    document
        .getElementById("transactionId")
        .focus();

    return;

}


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/payments`,
                {
                    method: "POST",

                    headers: {
                        "Content-Type":
                            "application/json",

                        "Authorization":
                            `Bearer ${token}`
                    },

                    body: JSON.stringify({

                        order_id:
                            Number(orderId),

                        payment_method:
                            paymentMethod,

                        transaction_id:
                            transactionId || null,

                        notes:
                            notes || null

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
                "Unable to create payment."
            );

        }


        closePaymentModal();


        showMessage(
            "Payment created successfully.",
            "success"
        );


        await loadPaymentData(token);


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to create payment.",
            "error"
        );

    }

}


/* =========================================
   CHANGE PAYMENT STATUS
========================================= */

async function changePaymentStatus(
    paymentId,
    newStatus
) {

    const token =
        localStorage.getItem(
            "access_token"
        );


    const payment =
        allPayments.find(
            item =>
            Number(item.id) ===
            Number(paymentId)
        );


    if (!payment) {
        return;
    }


    const oldStatus =
        String(
            payment.payment_status
        ).toUpperCase();


    if (oldStatus === newStatus) {
        return;
    }


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/payments/${paymentId}/status`,
                {
                    method: "PUT",

                    headers: {
                        "Content-Type":
                            "application/json",

                        "Authorization":
                            `Bearer ${token}`
                    },

                    body: JSON.stringify({

                        payment_status:
                            newStatus,

                        transaction_id:
                            payment.transaction_id,

                        notes:
                            payment.notes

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
                "Unable to update payment status."
            );

        }


        showMessage(
            "Payment status updated successfully.",
            "success"
        );


        await loadPaymentData(token);


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to update payment status.",
            "error"
        );


        await loadPaymentData(token);

    }

}


/* =========================================
   SEARCH + FILTER
========================================= */

function initializeSearch() {

    const searchInput =
        document.getElementById(
            "paymentSearch"
        );


    const statusFilter =
        document.getElementById(
            "paymentStatusFilter"
        );


    searchInput.addEventListener(
        "input",
        filterPayments
    );


    statusFilter.addEventListener(
        "change",
        filterPayments
    );

}


function filterPayments() {

    const search =
        document.getElementById(
            "paymentSearch"
        ).value
        .trim()
        .toLowerCase();


    const selectedStatus =
        document.getElementById(
            "paymentStatusFilter"
        ).value;


    const filtered =
        allPayments.filter(payment => {

            const order =
                allOrders.find(
                    order =>
                    Number(order.id) ===
                    Number(payment.order_id)
                );


            const customer =
                order
                ? allCustomers.find(
                    customer =>
                    Number(customer.id) ===
                    Number(order.customer_id)
                )
                : null;


            const searchableText =
                `
                ${payment.id}
                ${payment.order_id}
                ${order ? order.order_number : ""}
                ${customer ? customer.name : ""}
                ${payment.payment_method}
                ${payment.payment_status}
                `.toLowerCase();


            const matchesSearch =
                !search ||
                searchableText.includes(
                    search
                );


            const matchesStatus =
                selectedStatus === "ALL" ||
                String(
                    payment.payment_status
                ).toUpperCase() ===
                selectedStatus;


            return (
                matchesSearch &&
                matchesStatus
            );

        });


    renderPayments(filtered);

}


/* =========================================
   MODAL
========================================= */

function initializeModal() {

    const openButton =
        document.getElementById(
            "addPaymentBtn"
        );


    const emptyButton =
        document.getElementById(
            "emptyAddPaymentBtn"
        );


    const closeButton =
        document.getElementById(
            "closePaymentModal"
        );


    const cancelButton =
        document.getElementById(
            "cancelPaymentBtn"
        );


    const form =
        document.getElementById(
            "paymentForm"
        );


    openButton.addEventListener(
        "click",
        openPaymentModal
    );


    emptyButton.addEventListener(
        "click",
        openPaymentModal
    );


    closeButton.addEventListener(
        "click",
        closePaymentModal
    );


    cancelButton.addEventListener(
        "click",
        closePaymentModal
    );


    form.addEventListener(
        "submit",
        createPayment
    );

        /* =====================================
       UPI QR EVENTS
    ===================================== */

    const orderSelect =
        document.getElementById(
            "paymentOrderSelect"
        );


    const paymentMethod =
        document.getElementById(
            "paymentMethod"
        );


    orderSelect.addEventListener(
        "change",
        updatePaymentAmount
    );


    paymentMethod.addEventListener(
        "change",
        handlePaymentMethodChange
    );
}


function openPaymentModal() {

    document
        .getElementById("paymentModal")
        .classList.add("show");


    populateOrderSelect();

}


function closePaymentModal() {

    document
        .getElementById("paymentModal")
        .classList.remove("show");


    document
        .getElementById("paymentForm")
        .reset();

}

/* =========================================
   PAYMENT METHOD CHANGE
========================================= */

function handlePaymentMethodChange() {

    const paymentMethod =
        document.getElementById(
            "paymentMethod"
        ).value;


    const upiSection =
        document.getElementById(
            "upiPaymentSection"
        );


    if (paymentMethod === "UPI") {

        upiSection.classList.add("show");

        updatePaymentAmount();

    } else {

        upiSection.classList.remove("show");

        clearUpiQr();

    }

}


/* =========================================
   UPDATE PAYMENT AMOUNT
========================================= */

function updatePaymentAmount() {

    const orderId =
        Number(
            document.getElementById(
                "paymentOrderSelect"
            ).value
        );


    const order =
        allOrders.find(
            item =>
            Number(item.id) === orderId
        );


    const amount =
        order
        ? Number(order.total_amount)
        : 0;


    document.getElementById(
        "paymentAmountPreview"
    ).textContent =
        formatCurrency(amount);


    document.getElementById(
        "upiAmountDisplay"
    ).textContent =
        formatCurrency(amount);


    document.getElementById(
        "upiIdDisplay"
    ).textContent =
        BUSINESS_UPI_ID;


    if (
        document.getElementById(
            "paymentMethod"
        ).value === "UPI" &&
        amount > 0
    ) {

        generateUpiQr(
            order,
            amount
        );

    }

}


/* =========================================
   GENERATE UPI QR
========================================= */

function generateUpiQr(
    order,
    amount
) {

    const qrContainer =
        document.getElementById(
            "upiQrCode"
        );


    if (!qrContainer) {
        return;
    }


    qrContainer.innerHTML = "";


    if (
        !BUSINESS_UPI_ID ||
        BUSINESS_UPI_ID ===
        "YOUR_UPI_ID@upi"
    ) {

        qrContainer.innerHTML = `
            <div style="
                text-align:center;
                color:#b45309;
                font-size:13px;
                max-width:220px;
                line-height:1.5;
            ">
                <i class="fa-solid fa-triangle-exclamation"
                   style="font-size:28px;margin-bottom:10px;">
                </i>

                <br>

                Add the real business UPI ID
                in payments.js to generate
                the payment QR.
            </div>
        `;

        return;

    }


    if (
        typeof QRCode ===
        "undefined"
    ) {

        qrContainer.innerHTML = `
            <div style="
                color:#dc2626;
                text-align:center;
                font-size:13px;
            ">
                QR generator could not be loaded.
                Check your internet connection.
            </div>
        `;

        return;

    }


    const orderNumber =
        order &&
        order.order_number
        ? order.order_number
        : `Order ${order.id}`;


    /*
        Standard UPI payment URI.

        The amount is taken directly
        from the selected order.
    */

    const upiUrl =
        "upi://pay" +
        `?pa=${encodeURIComponent(
            BUSINESS_UPI_ID
        )}` +
        `&pn=${encodeURIComponent(
            BUSINESS_UPI_NAME
        )}` +
        `&am=${amount.toFixed(2)}` +
        `&cu=INR` +
        `&tn=${encodeURIComponent(
            `Payment for ${orderNumber}`
        )}`;


    console.log(
        "UPI payment URI:",
        upiUrl
    );


    new QRCode(
        qrContainer,
        {
            text: upiUrl,

            width: 220,

            height: 220,

            colorDark: "#111111",

            colorLight: "#ffffff",

            correctLevel:
                QRCode.CorrectLevel.H
        }
    );

}


/* =========================================
   CLEAR UPI QR
========================================= */

function clearUpiQr() {

    const qrContainer =
        document.getElementById(
            "upiQrCode"
        );


    if (qrContainer) {

        qrContainer.innerHTML = "";

    }


    const amount =
        document.getElementById(
            "paymentAmountPreview"
        );


    const upiAmount =
        document.getElementById(
            "upiAmountDisplay"
        );


    if (amount) {

        amount.textContent =
            "₹0.00";

    }


    if (upiAmount) {

        upiAmount.textContent =
            "₹0.00";

    }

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
            "paymentsMessage"
        );


    element.textContent =
        message;


    element.className =
        `payments-message ${type}`;


    setTimeout(() => {

        element.className =
            "payments-message";

        element.textContent =
            "";

    }, 4000);

}


/* =========================================
   LOGOUT
========================================= */

function initializeLogout() {

    document
        .querySelectorAll(".logout")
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


    const date =
        new Date(value);


    if (Number.isNaN(date.getTime())) {
        return "-";
    }


    return date.toLocaleDateString(
        "en-IN",
        {
            day: "2-digit",
            month: "short",
            year: "numeric"
        }
    );

}


function formatMethod(value) {

    if (!value) {
        return "-";
    }


    return String(value)
        .toLowerCase()
        .replaceAll("_", " ")
        .replace(/\b\w/g, char =>
            char.toUpperCase()
        );

}


function escapeHtml(value) {

    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");

}