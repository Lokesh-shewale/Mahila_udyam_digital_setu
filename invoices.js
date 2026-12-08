/* =========================================================
   MAHILA UDYAM SETU
   INVOICES JAVASCRIPT
========================================================= */

const API_BASE_URL =
    "http://127.0.0.1:8000/api/v1";


let allInvoices = [];
let allOrders = [];
let allCustomers = [];


/* =========================================================
   INITIALIZE
========================================================= */

document.addEventListener(
    "DOMContentLoaded",
    initializeInvoices
);


async function initializeInvoices() {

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

    initializeMobileMenu();

    await loadInvoiceData(token);

}


/* =========================================================
   LOAD DATA
========================================================= */

async function loadInvoiceData(token) {

    try {

        const [
            invoicesResponse,
            ordersResponse,
            customersResponse
        ] = await Promise.all([

            fetch(
                `${API_BASE_URL}/invoices`, {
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
            invoicesResponse.status === 401 ||
            ordersResponse.status === 401 ||
            customersResponse.status === 401
        ) {

            logoutUser();

            return;

        }


        if (!invoicesResponse.ok ||
            !ordersResponse.ok ||
            !customersResponse.ok
        ) {

            throw new Error(
                "Unable to load invoice data."
            );

        }


        allInvoices =
            await invoicesResponse.json();


        allOrders =
            await ordersResponse.json();


        allCustomers =
            await customersResponse.json();


        renderInvoices(
            allInvoices
        );


        populateOrderSelect();


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to load invoices.",
            "error"
        );

    }

}


/* =========================================================
   RENDER INVOICES
========================================================= */

function renderInvoices(invoices) {

    const tableBody =
        document.getElementById(
            "invoicesTableBody"
        );


    const empty =
        document.getElementById(
            "invoicesEmpty"
        );


    updateStatistics(
        invoices
    );


    if (!invoices.length) {

        tableBody.innerHTML = "";

        empty.style.display =
            "block";

        return;

    }


    empty.style.display =
        "none";


    tableBody.innerHTML =
        invoices.map(
            invoice => {

                const order =
                    allOrders.find(
                        item =>
                        Number(item.id) ===
                        Number(invoice.order_id)
                    );


                const customer =
                    allCustomers.find(
                        item =>
                        Number(item.id) ===
                        Number(invoice.customer_id)
                    );


                const paymentStatus =
                    String(
                        invoice.payment_status ||
                        "UNPAID"
                    ).toUpperCase();


                const invoiceStatus =
                    String(
                        invoice.invoice_status ||
                        "GENERATED"
                    ).toUpperCase();


                return `

                <tr>

                    <td>

                        <div class="invoice-number">

                            ${escapeHtml(
                                invoice.invoice_number
                            )}

                        </div>

                    </td>


                    <td>

                        <div class="invoice-order">

                            ${
                                order
                                    ? escapeHtml(
                                        order.order_number
                                      )
                                    : `Order #${invoice.order_id}`
                            }

                        </div>

                    </td>


                    <td>

                        <div class="invoice-customer">

                            ${
                                customer
                                    ? escapeHtml(
                                        customer.name
                                      )
                                    : `Customer #${invoice.customer_id}`
                            }

                        </div>

                    </td>


                    <td>

                        ${formatDate(
                            invoice.issued_at
                        )}

                    </td>


                    <td>

                        ${formatDate(
                            invoice.due_date
                        )}

                    </td>


                    <td>

                        <div class="invoice-amount">

                            ${formatCurrency(
                                invoice.total_amount
                            )}

                        </div>

                    </td>


                    <td>

                        <span class="
                            invoice-payment-status
                            invoice-payment-${paymentStatus.toLowerCase()}
                        ">

                            ${paymentStatus}

                        </span>

                    </td>


                    <td>

                        <span class="
                            invoice-status
                            invoice-status-${invoiceStatus.toLowerCase()}
                        ">

                            ${invoiceStatus}

                        </span>

                    </td>


                    <td>

                        <div class="invoice-action-buttons">

                            <button
                                class="invoice-action-btn view"
                                onclick="viewInvoice(${invoice.id})"
                                title="View Invoice"
                            >

                                <i class="fa-solid fa-eye"></i>

                            </button>

                        </div>

                    </td>

                </tr>

                `;

            }
        ).join("");

}


/* =========================================================
   STATISTICS
========================================================= */

function updateStatistics(invoices) {

    document.getElementById(
        "invoiceCount"
    ).textContent =
        `${invoices.length} ${
            invoices.length === 1
                ? "invoice"
                : "invoices"
        }`;


    document.getElementById(
        "totalInvoices"
    ).textContent =
        invoices.length;


    document.getElementById(
        "paidInvoices"
    ).textContent =
        invoices.filter(
            invoice =>
                invoice.payment_status ===
                "PAID"
        ).length;


    document.getElementById(
        "unpaidInvoices"
    ).textContent =
        invoices.filter(
            invoice =>
                invoice.payment_status ===
                    "UNPAID" ||
                invoice.payment_status ===
                    "PENDING"
        ).length;


    document.getElementById(
        "failedInvoices"
    ).textContent =
        invoices.filter(
            invoice =>
                invoice.payment_status ===
                    "FAILED" ||
                invoice.payment_status ===
                    "REFUNDED"
        ).length;

}


/* =========================================================
   SEARCH + FILTER
========================================================= */

function initializeSearch() {

    const search =
        document.getElementById(
            "invoiceSearch"
        );


    const filter =
        document.getElementById(
            "invoiceStatusFilter"
        );


    search.addEventListener(
        "input",
        filterInvoices
    );


    filter.addEventListener(
        "change",
        filterInvoices
    );

}


function filterInvoices() {

    const search =
        document.getElementById(
            "invoiceSearch"
        )
        .value
        .toLowerCase()
        .trim();


    const status =
        document.getElementById(
            "invoiceStatusFilter"
        )
        .value;


    const filtered =
        allInvoices.filter(
            invoice => {

                const order =
                    allOrders.find(
                        item =>
                            Number(item.id) ===
                            Number(invoice.order_id)
                    );


                const customer =
                    allCustomers.find(
                        item =>
                            Number(item.id) ===
                            Number(invoice.customer_id)
                    );


                const invoiceNumber =
                    String(
                        invoice.invoice_number || ""
                    ).toLowerCase();


                const orderNumber =
                    order
                        ? String(
                            order.order_number
                          ).toLowerCase()
                        : "";


                const customerName =
                    customer
                        ? String(
                            customer.name
                          ).toLowerCase()
                        : "";


                const matchesSearch =
                    invoiceNumber.includes(search) ||
                    orderNumber.includes(search) ||
                    customerName.includes(search);


                const paymentStatus =
                    String(
                        invoice.payment_status ||
                        "UNPAID"
                    ).toUpperCase();


                const matchesStatus =
                    status === "ALL" ||
                    paymentStatus === status;


                return (
                    matchesSearch &&
                    matchesStatus
                );

            }
        );


    renderInvoices(
        filtered
    );

}


/* =========================================================
   ORDER SELECT
========================================================= */

function populateOrderSelect() {

    const select =
        document.getElementById(
            "invoiceOrder"
        );


    if (!select) {

        return;

    }


    const invoicedOrderIds =
        new Set(
            allInvoices.map(
                invoice =>
                    Number(invoice.order_id)
            )
        );


    const availableOrders =
        allOrders.filter(
            order => {

                const status =
                    String(
                        order.status || ""
                    ).toUpperCase();


                return (
                    !invoicedOrderIds.has(
                        Number(order.id)
                    ) &&
                    status !== "CANCELLED"
                );

            }
        );


    select.innerHTML = `

        <option value="">
            Select Order
        </option>

    `;


    availableOrders.forEach(
        order => {

            const customer =
                allCustomers.find(
                    item =>
                        Number(item.id) ===
                        Number(order.customer_id)
                );


            const customerName =
                customer
                    ? customer.name
                    : `Customer #${order.customer_id}`;


            const option =
                document.createElement(
                    "option"
                );


            option.value =
                order.id;


            option.textContent =
                `${order.order_number} — ${customerName} — ${formatCurrency(order.total_amount)}`;


            select.appendChild(
                option
            );

        }
    );


    if (!availableOrders.length) {

        const option =
            document.createElement(
                "option"
            );


        option.value = "";


        option.textContent =
            "No eligible orders available";


        option.disabled =
            true;


        select.appendChild(
            option
        );

    }

}


/* =========================================================
   CREATE INVOICE
========================================================= */

async function createInvoice(
    event
) {

    event.preventDefault();


    const token =
        localStorage.getItem(
            "access_token"
        );


    if (!token) {

        logoutUser();

        return;

    }


    const orderId =
        document.getElementById(
            "invoiceOrder"
        ).value;


    const dueDate =
        document.getElementById(
            "invoiceDueDate"
        ).value;


    const notes =
        document.getElementById(
            "invoiceNotes"
        ).value.trim();


    if (!orderId) {

        showMessage(
            "Please select an order.",
            "error"
        );

        return;

    }


    const payload = {

        order_id:
            Number(orderId),

        due_date:
            dueDate
                ? new Date(
                    dueDate
                  ).toISOString()
                : null,

        notes:
            notes || null

    };


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/invoices`,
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
                "Unable to create invoice."
            );

        }


        showMessage(
            "Invoice created successfully.",
            "success"
        );


        closeInvoiceModal();


        document.getElementById(
            "invoiceForm"
        ).reset();


        await loadInvoiceData(
            token
        );


    } catch (error) {

        console.error(error);

        showMessage(
            error.message ||
            "Unable to create invoice.",
            "error"
        );

    }

}


/* =========================================================
   VIEW INVOICE
========================================================= */

function viewInvoice(
    invoiceId
) {

    const invoice =
        allInvoices.find(
            item =>
                Number(item.id) ===
                Number(invoiceId)
        );


    if (!invoice) {

        return;

    }


    const order =
        allOrders.find(
            item =>
                Number(item.id) ===
                Number(invoice.order_id)
        );


    const customer =
        allCustomers.find(
            item =>
                Number(item.id) ===
                Number(invoice.customer_id)
        );


    document.getElementById(
        "viewInvoiceNumber"
    ).textContent =
        invoice.invoice_number;


    const content =
        document.getElementById(
            "invoiceDetailsContent"
        );


    content.innerHTML = `

        <div class="invoice-detail-grid">


            <div class="invoice-detail-box">

                <span>
                    Invoice Number
                </span>

                <strong>
                    ${escapeHtml(
                        invoice.invoice_number
                    )}
                </strong>

            </div>


            <div class="invoice-detail-box">

                <span>
                    Order
                </span>

                <strong>
                    ${
                        order
                            ? escapeHtml(
                                order.order_number
                              )
                            : `Order #${invoice.order_id}`
                    }
                </strong>

            </div>


            <div class="invoice-detail-box">

                <span>
                    Customer
                </span>

                <strong>
                    ${
                        customer
                            ? escapeHtml(
                                customer.name
                              )
                            : `Customer #${invoice.customer_id}`
                    }
                </strong>

            </div>


            <div class="invoice-detail-box">

                <span>
                    Issued Date
                </span>

                <strong>
                    ${formatDate(
                        invoice.issued_at
                    )}
                </strong>

            </div>


            <div class="invoice-detail-box">

                <span>
                    Due Date
                </span>

                <strong>
                    ${formatDate(
                        invoice.due_date
                    )}
                </strong>

            </div>


            <div class="invoice-detail-box">

                <span>
                    Payment Status
                </span>

                <strong>
                    ${escapeHtml(
                        invoice.payment_status
                    )}
                </strong>

            </div>


            <div class="invoice-detail-box">

                <span>
                    Invoice Status
                </span>

                <strong>
                    ${escapeHtml(
                        invoice.invoice_status
                    )}
                </strong>

            </div>

        </div>


        <div class="invoice-detail-total">


            <div class="invoice-detail-total-row">

                <span>
                    Subtotal
                </span>

                <strong>
                    ${formatCurrency(
                        invoice.subtotal
                    )}
                </strong>

            </div>


            <div class="invoice-detail-total-row">

                <span>
                    Tax
                </span>

                <strong>
                    ${formatCurrency(
                        invoice.tax_amount
                    )}
                </strong>

            </div>


            <div class="invoice-detail-total-row">

                <span>
                    Discount
                </span>

                <strong>
                    - ${formatCurrency(
                        invoice.discount_amount
                    )}
                </strong>

            </div>


            <div class="
                invoice-detail-total-row
                final
            ">

                <span>
                    Total
                </span>

                <strong>
                    ${formatCurrency(
                        invoice.total_amount
                    )}
                </strong>

            </div>


            ${
                invoice.notes
                    ? `

                    <div
                        style="
                            margin-top:18px;
                            padding:14px;
                            background:#f8f8fa;
                            border-radius:10px;
                            color:#555;
                            font-size:13px;
                        "
                    >

                        <strong>
                            Notes
                        </strong>

                        <div style="margin-top:6px;">
                            ${escapeHtml(
                                invoice.notes
                            )}
                        </div>

                    </div>

                    `
                    : ""
            }

        </div>

    `;


    document.getElementById(
        "viewInvoiceModal"
    ).classList.add(
        "show"
    );

}


/* =========================================================
   MODAL
========================================================= */

function initializeModals() {

    document.getElementById(
        "createInvoiceBtn"
    ).addEventListener(
        "click",
        openInvoiceModal
    );


    document.getElementById(
        "closeInvoiceModal"
    ).addEventListener(
        "click",
        closeInvoiceModal
    );


    document.getElementById(
        "cancelInvoiceBtn"
    ).addEventListener(
        "click",
        closeInvoiceModal
    );


    document.getElementById(
        "invoiceForm"
    ).addEventListener(
        "submit",
        createInvoice
    );


    document.getElementById(
        "closeViewInvoiceModal"
    ).addEventListener(
        "click",
        closeViewInvoiceModal
    );


    document.getElementById(
        "closeViewInvoiceBtn"
    ).addEventListener(
        "click",
        closeViewInvoiceModal
    );

}


function openInvoiceModal() {

    document.getElementById(
        "invoiceForm"
    ).reset();


    populateOrderSelect();


    document.getElementById(
        "invoiceModal"
    ).classList.add(
        "show"
    );

}


function closeInvoiceModal() {

    document.getElementById(
        "invoiceModal"
    ).classList.remove(
        "show"
    );

}


function closeViewInvoiceModal() {

    document.getElementById(
        "viewInvoiceModal"
    ).classList.remove(
        "show"
    );

}


/* =========================================================
   MOBILE MENU
========================================================= */

function initializeMobileMenu() {

    const menu =
        document.getElementById(
            "mobileMenu"
        );


    if (!menu) {

        return;

    }


    menu.addEventListener(
        "click",
        () => {

            document
                .querySelector(
                    ".sidebar"
                )
                .classList.toggle(
                    "show"
                );

        }
    );

}


/* =========================================================
   LOGOUT
========================================================= */

function initializeLogout() {

    document
        .querySelectorAll(
            ".logout"
        )
        .forEach(
            button => {

                button.addEventListener(
                    "click",
                    event => {

                        event.preventDefault();

                        logoutUser();

                    }
                );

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


/* =========================================================
   MESSAGE
========================================================= */

function showMessage(
    message,
    type
) {

    const element =
        document.getElementById(
            "invoiceMessage"
        );


    element.textContent =
        message;


    element.className =
        `invoice-message ${type}`;


    setTimeout(
        () => {

            element.className =
                "invoice-message";

        },
        4000
    );

}


/* =========================================================
   HELPERS
========================================================= */

function formatCurrency(
    value
) {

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


function formatDate(
    value
) {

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


function escapeHtml(
    value
) {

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