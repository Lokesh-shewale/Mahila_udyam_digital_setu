/* =========================================
   MAHILA UDYAM SETU
   CUSTOMERS JAVASCRIPT
========================================= */

const API_BASE_URL =
    "http://127.0.0.1:8000/api/v1";


let allCustomers = [];

let editingCustomerId = null;


/* =========================================
   INITIALIZE
========================================= */

document.addEventListener(
    "DOMContentLoaded",
    () => {

        initializeCustomersPage();

    }
);


/* =========================================
   INITIALIZE PAGE
========================================= */

async function initializeCustomersPage() {

    const token =
        localStorage.getItem(
            "access_token"
        );


    if (!token) {

        window.location.href =
            "login.html";

        return;

    }


    initializeMobileSidebar();

    initializeLogout();

    initializeCustomerModal();

    initializeCustomerSearch();

    await loadCustomers(token);

}


/* =========================================
   LOAD CUSTOMERS
========================================= */

async function loadCustomers(token) {

    const tableBody =
        document.getElementById(
            "customersTableBody"
        );


    if (tableBody) {

        tableBody.innerHTML = `
            <tr>
                <td colspan="6">
                    <div class="customers-loading">
                        <i class="fa-solid fa-spinner fa-spin"></i>
                        Loading customers...
                    </div>
                </td>
            </tr>
        `;

    }


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/customers`, {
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


        const responseData =
            await response
            .json()
            .catch(() => []);


        if (!response.ok) {

            throw new Error(
                getApiErrorMessage(
                    responseData,
                    "Could not load customers."
                )
            );

        }


        allCustomers =
            Array.isArray(responseData) ?
            responseData : [];


        renderCustomers(
            allCustomers
        );


    } catch (error) {

        console.error(
            "Could not load customers:",
            error
        );


        if (tableBody) {

            tableBody.innerHTML = `
                <tr>
                    <td colspan="6">
                        <div class="customers-loading">
                            ${escapeHtml(
                                error.message ||
                                "Could not load customers."
                            )}
                        </div>
                    </td>
                </tr>
            `;

        }

    }

}


/* =========================================
   RENDER CUSTOMERS
========================================= */

function renderCustomers(
    customers
) {

    const tableBody =
        document.getElementById(
            "customersTableBody"
        );


    const emptyState =
        document.getElementById(
            "customersEmpty"
        );


    const countElement =
        document.getElementById(
            "customerCount"
        );


    if (!tableBody) {

        return;

    }


    if (countElement) {

        countElement.textContent =
            `${customers.length} ${
                customers.length === 1
                    ? "customer"
                    : "customers"
            }`;

    }


    if (!customers.length) {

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
        customers
        .map(
            customer =>
            createCustomerRow(
                customer
            )
        )
        .join("");

}


/* =========================================
   CREATE CUSTOMER ROW
========================================= */

function createCustomerRow(
    customer
) {

    const id =
        Number(customer.id);


    const name =
        customer.name ||
        "Unnamed Customer";


    const mobile =
        customer.mobile ||
        "—";


    const email =
        customer.email ||
        "—";


    const city =
        customer.city ||
        "";


    const state =
        customer.state ||
        "";


    let location = "—";


    if (city && state) {

        location =
            `${city}, ${state}`;

    } else if (city) {

        location =
            city;

    } else if (state) {

        location =
            state;

    }


    const status =
        String(
            customer.status ||
            "ACTIVE"
        ).toUpperCase();


    const statusClass =
        status === "ACTIVE" ?
        "active" :
        "inactive";


    const initials =
        getInitials(name);


    return `
        <tr>

            <td>

                <div class="customer-info">

                    <div class="customer-avatar">
                        ${escapeHtml(initials)}
                    </div>

                    <div>

                        <div class="customer-name">
                            ${escapeHtml(name)}
                        </div>

                        ${
                            customer.address
                                ? `
                                    <div class="customer-address">
                                        ${escapeHtml(
                                            customer.address
                                        )}
                                    </div>
                                `
                                : ""
                        }

                    </div>

                </div>

            </td>


            <td>
                ${escapeHtml(mobile)}
            </td>


            <td>
                ${escapeHtml(email)}
            </td>


            <td>
                ${escapeHtml(location)}
            </td>


            <td>

                <span
                    class="customer-status ${statusClass}"
                >
                    ${escapeHtml(status)}
                </span>

            </td>


            <td>

                <div class="customer-actions">

                    <button
                        type="button"
                        class="customer-action-btn customer-edit-btn"
                        title="Edit Customer"
                        onclick="openEditCustomerModal(${id})"
                    >
                        <i class="fa-solid fa-pen"></i>
                    </button>


                    <button
                        type="button"
                        class="customer-action-btn customer-delete-btn"
                        title="Delete Customer"
                        onclick="deleteCustomer(${id})"
                    >
                        <i class="fa-solid fa-trash"></i>
                    </button>

                </div>

            </td>

        </tr>
    `;

}


/* =========================================
   SEARCH
========================================= */

function initializeCustomerSearch() {

    const searchInput =
        document.getElementById(
            "customerSearch"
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

                renderCustomers(
                    allCustomers
                );

                return;

            }


            const filteredCustomers =
                allCustomers.filter(
                    customer => {

                        const searchableText = [

                            customer.name,

                            customer.email,

                            customer.mobile,

                            customer.city,

                            customer.state,

                            customer.pincode,

                            customer.address

                        ]
                            .filter(Boolean)
                            .join(" ")
                            .toLowerCase();


                        return searchableText.includes(
                            searchTerm
                        );

                    }
                );


            renderCustomers(
                filteredCustomers
            );

        }
    );

}


/* =========================================
   INITIALIZE MODAL
========================================= */

function initializeCustomerModal() {

    const addButton =
        document.getElementById(
            "addCustomerButton"
        );


    const emptyAddButton =
        document.getElementById(
            "emptyAddCustomerButton"
        );


    const closeButton =
        document.getElementById(
            "closeCustomerModal"
        );


    const cancelButton =
        document.getElementById(
            "cancelCustomerButton"
        );


    const overlay =
        document.getElementById(
            "customerModalOverlay"
        );


    const form =
        document.getElementById(
            "customerForm"
        );


    if (addButton) {

        addButton.addEventListener(
            "click",
            openAddCustomerModal
        );

    }


    if (emptyAddButton) {

        emptyAddButton.addEventListener(
            "click",
            openAddCustomerModal
        );

    }


    if (closeButton) {

        closeButton.addEventListener(
            "click",
            closeCustomerModal
        );

    }


    if (cancelButton) {

        cancelButton.addEventListener(
            "click",
            closeCustomerModal
        );

    }


    if (overlay) {

        overlay.addEventListener(
            "click",
            closeCustomerModal
        );

    }


    if (form) {

        form.addEventListener(
            "submit",
            handleCustomerSubmit
        );

    }

}


/* =========================================
   OPEN ADD CUSTOMER MODAL
========================================= */

function openAddCustomerModal() {

    editingCustomerId = null;


    const modal =
        document.getElementById(
            "customerModal"
        );


    const title =
        modal?.querySelector(
            ".customer-modal-header h2"
        );


    const description =
        modal?.querySelector(
            ".customer-modal-header p"
        );


    const saveButton =
        document.getElementById(
            "saveCustomerButton"
        );


    clearCustomerForm();


    if (title) {

        title.textContent =
            "Add Customer";

    }


    if (description) {

        description.textContent =
            "Enter the details of your new customer.";

    }


    if (saveButton) {

        saveButton.innerHTML =
            '<i class="fa-solid fa-plus"></i> Add Customer';

    }


    hideCustomerFormError();


    if (modal) {

        modal.classList.add(
            "show"
        );

    }


    focusCustomerName();

}


/* =========================================
   OPEN EDIT CUSTOMER MODAL
========================================= */

function openEditCustomerModal(
    customerId
) {

    const customer =
        allCustomers.find(
            item =>
                Number(item.id) ===
                Number(customerId)
        );


    if (!customer) {

        showMessage(
            "Customer not found.",
            "error"
        );

        return;

    }


    editingCustomerId =
        Number(customer.id);


    const modal =
        document.getElementById(
            "customerModal"
        );


    if (!modal) {

        return;

    }


    const nameInput =
        document.getElementById(
            "customerName"
        );


    const mobileInput =
        document.getElementById(
            "customerMobile"
        );


    const emailInput =
        document.getElementById(
            "customerEmail"
        );


    const addressInput =
        document.getElementById(
            "customerAddress"
        );


    const cityInput =
        document.getElementById(
            "customerCity"
        );


    const stateInput =
        document.getElementById(
            "customerState"
        );


    const pincodeInput =
        document.getElementById(
            "customerPincode"
        );


    const notesInput =
        document.getElementById(
            "customerNotes"
        );


    const statusInput =
        document.getElementById(
            "customerStatus"
        );


    if (nameInput) {

        nameInput.value =
            customer.name || "";

    }


    if (mobileInput) {

        mobileInput.value =
            customer.mobile || "";

    }


    if (emailInput) {

        emailInput.value =
            customer.email || "";

    }


    if (addressInput) {

        addressInput.value =
            customer.address || "";

    }


    if (cityInput) {

        cityInput.value =
            customer.city || "";

    }


    if (stateInput) {

        stateInput.value =
            customer.state || "";

    }


    if (pincodeInput) {

        pincodeInput.value =
            customer.pincode || "";

    }


    if (notesInput) {

        notesInput.value =
            customer.notes || "";

    }


    if (statusInput) {

        statusInput.value =
            customer.status || "ACTIVE";

    }


    const title =
        modal.querySelector(
            ".customer-modal-header h2"
        );


    const description =
        modal.querySelector(
            ".customer-modal-header p"
        );


    const saveButton =
        document.getElementById(
            "saveCustomerButton"
        );


    if (title) {

        title.textContent =
            "Edit Customer";

    }


    if (description) {

        description.textContent =
            "Update your customer details.";

    }


    if (saveButton) {

        saveButton.innerHTML =
            '<i class="fa-solid fa-pen"></i> Update Customer';

    }


    hideCustomerFormError();


    modal.classList.add(
        "show"
    );


    focusCustomerName();

}


/* =========================================
   HANDLE CUSTOMER SUBMIT
========================================= */

async function handleCustomerSubmit(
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


    const nameInput =
        document.getElementById(
            "customerName"
        );


    const name =
        nameInput
            ? nameInput.value.trim()
            : "";


    if (!name) {

        showCustomerFormError(
            "Customer name is required."
        );

        return;

    }


    if (name.length < 2) {

        showCustomerFormError(
            "Customer name must contain at least 2 characters."
        );

        return;

    }


    /*
        Save this BEFORE making the request.

        Important:
        closeCustomerModal() resets
        editingCustomerId to null.
    */

    const isEditing =
        editingCustomerId !== null;


    const customerData = {

        name: name,

        email:
            getOptionalValue(
                "customerEmail"
            ),

        mobile:
            getOptionalValue(
                "customerMobile"
            ),

        address:
            getOptionalValue(
                "customerAddress"
            ),

        city:
            getOptionalValue(
                "customerCity"
            ),

        state:
            getOptionalValue(
                "customerState"
            ),

        pincode:
            getOptionalValue(
                "customerPincode"
            ),

        notes:
            getOptionalValue(
                "customerNotes"
            )

    };


    /*
        CREATE endpoint automatically
        creates the customer as ACTIVE.

        UPDATE endpoint can change status.
    */

    if (isEditing) {

        const statusInput =
            document.getElementById(
                "customerStatus"
            );


        customerData.status =
            statusInput
                ? statusInput.value
                : "ACTIVE";

    }


    const saveButton =
        document.getElementById(
            "saveCustomerButton"
        );


    const originalButtonHTML =
        saveButton
            ? saveButton.innerHTML
            : "";


    if (saveButton) {

        saveButton.disabled =
            true;


        saveButton.innerHTML =
            '<i class="fa-solid fa-spinner fa-spin"></i> Saving...';

    }


    try {

        let url =
            `${API_BASE_URL}/customers`;


        let method =
            "POST";


        if (isEditing) {

            url =
                `${API_BASE_URL}/customers/${editingCustomerId}`;

            method =
                "PUT";

        }


        const response =
            await fetch(
                url,
                {
                    method: method,

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    },

                    body:
                        JSON.stringify(
                            customerData
                        )

                }
            );


        if (response.status === 401) {

            logoutUser();

            return;

        }


        const responseData =
            await response
                .json()
                .catch(() => ({}));


        if (!response.ok) {

            throw new Error(
                getApiErrorMessage(
                    responseData,
                    isEditing
                        ? "Could not update customer."
                        : "Could not add customer."
                )
            );

        }


        closeCustomerModal();


        await loadCustomers(
            token
        );


        /*
            Use isEditing here instead of
            editingCustomerId because the modal
            has already been closed.
        */

        showMessage(
            isEditing
                ? "Customer updated successfully."
                : "Customer added successfully.",
            "success"
        );


    } catch (error) {

        console.error(
            "Customer save error:",
            error
        );


        showCustomerFormError(
            error.message ||
            "Could not save customer."
        );


    } finally {

        if (saveButton) {

            saveButton.disabled =
                false;


            saveButton.innerHTML =
                originalButtonHTML;

        }

    }

}


/* =========================================
   DELETE CUSTOMER
========================================= */

async function deleteCustomer(
    customerId
) {

    const customer =
        allCustomers.find(
            item =>
                Number(item.id) ===
                Number(customerId)
        );


    const customerName =
        customer?.name ||
        "this customer";


    const confirmed =
        confirm(
            `Are you sure you want to delete ${customerName}?`
        );


    if (!confirmed) {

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
                `${API_BASE_URL}/customers/${customerId}`,
                {
                    method: "DELETE",

                    headers: {

                        "Authorization":
                            `Bearer ${token}`,

                        "Content-Type":
                            "application/json"

                    }
                }
            );


        if (response.status === 401) {

            logoutUser();

            return;

        }


        const responseData =
            await response
                .json()
                .catch(() => ({}));


        if (!response.ok) {

            throw new Error(
                getApiErrorMessage(
                    responseData,
                    "Could not delete customer."
                )
            );

        }


        await loadCustomers(
            token
        );


        showMessage(
            "Customer deleted successfully.",
            "success"
        );


    } catch (error) {

        console.error(
            "Could not delete customer:",
            error
        );


        showMessage(
            error.message ||
            "Could not delete customer.",
            "error"
        );

    }

}


/* =========================================
   CLOSE MODAL
========================================= */

function closeCustomerModal() {

    const modal =
        document.getElementById(
            "customerModal"
        );


    if (modal) {

        modal.classList.remove(
            "show"
        );

    }


    editingCustomerId =
        null;


    hideCustomerFormError();

}


/* =========================================
   CLEAR FORM
========================================= */

function clearCustomerForm() {

    const form =
        document.getElementById(
            "customerForm"
        );


    if (form) {

        form.reset();

    }


    const statusInput =
        document.getElementById(
            "customerStatus"
        );


    if (statusInput) {

        statusInput.value =
            "ACTIVE";

    }

}


/* =========================================
   FOCUS CUSTOMER NAME
========================================= */

function focusCustomerName() {

    const nameInput =
        document.getElementById(
            "customerName"
        );


    if (nameInput) {

        setTimeout(
            () => {

                nameInput.focus();

            },
            100
        );

    }

}


/* =========================================
   OPTIONAL VALUE
========================================= */

function getOptionalValue(
    elementId
) {

    const element =
        document.getElementById(
            elementId
        );


    if (!element) {

        return null;

    }


    const value =
        element.value.trim();


    return value
        ? value
        : null;

}


/* =========================================
   FORM ERROR
========================================= */

function showCustomerFormError(
    message
) {

    const element =
        document.getElementById(
            "customerFormError"
        );


    if (!element) {

        return;

    }


    element.textContent =
        message;


    element.style.display =
        "block";

}


function hideCustomerFormError() {

    const element =
        document.getElementById(
            "customerFormError"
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
            "customersMessage"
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
   GET INITIALS
========================================= */

function getInitials(
    name
) {

    const words =
        String(name)
            .trim()
            .split(/\s+/)
            .filter(Boolean);


    if (!words.length) {

        return "C";

    }


    if (words.length === 1) {

        return words[0]
            .substring(0, 2)
            .toUpperCase();

    }


    return (
        words[0][0] +
        words[words.length - 1][0]
    ).toUpperCase();

}


/* =========================================
   API ERROR
========================================= */

function getApiErrorMessage(
    responseData,
    fallback
) {

    if (
        responseData &&
        responseData.detail
    ) {

        if (
            Array.isArray(
                responseData.detail
            )
        ) {

            return responseData.detail
                .map(
                    error =>
                        error.msg ||
                        "Invalid value"
                )
                .join(", ");

        }


        return String(
            responseData.detail
        );

    }


    if (
        responseData &&
        responseData.message
    ) {

        return String(
            responseData.message
        );

    }


    return fallback;

}


/* =========================================
   HTML ESCAPE
========================================= */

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