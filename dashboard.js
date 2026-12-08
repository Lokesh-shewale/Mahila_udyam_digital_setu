/* =========================================
   MAHILA UDYAM SETU
   DASHBOARD JAVASCRIPT
========================================= */

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";


document.addEventListener("DOMContentLoaded", () => {

    initializeDashboard();

});


/* =========================================
   INITIALIZE DASHBOARD
========================================= */

async function initializeDashboard() {

    const token = localStorage.getItem("access_token");

    /*
        Dashboard is a protected page.
        If there is no token, send the user
        back to login.
    */

    if (!token) {

        window.location.href = "login.html";

        return;

    }


    initializeMobileSidebar();

    initializeSidebarNavigation();

    initializeLogout();

    await loadDashboardData(token);

}


/* =========================================
   MOBILE SIDEBAR
========================================= */

function initializeMobileSidebar() {

    const mobileMenu =
        document.getElementById("mobileMenu");

    const sidebar =
        document.querySelector(".sidebar");


    if (!mobileMenu || !sidebar) {
        return;
    }


    mobileMenu.addEventListener("click", () => {

        sidebar.classList.toggle("open");

    });


    document.addEventListener("click", (event) => {

        if (window.innerWidth > 768) {
            return;
        }


        if (
            sidebar.classList.contains("open") &&
            !sidebar.contains(event.target) &&
            !mobileMenu.contains(event.target)
        ) {

            sidebar.classList.remove("open");

        }

    });

}


/* =========================================
   SIDEBAR NAVIGATION
========================================= */

function initializeSidebarNavigation() {

    const navItems =
        document.querySelectorAll(".nav-item");


    navItems.forEach((item) => {

        item.addEventListener("click", function(event) {

            /*
                Prevent empty # links from
                jumping to the top of the page.
            */

            if (this.getAttribute("href") === "#") {

                event.preventDefault();

            }


            navItems.forEach((nav) => {

                nav.classList.remove("active");

            });


            this.classList.add("active");

        });

    });

}


/* =========================================
   LOAD DASHBOARD DATA
========================================= */

async function loadDashboardData(token) {

    try {

        const response = await fetch(
            `${API_BASE_URL}/dashboard`, {
                method: "GET",

                headers: {
                    "Authorization": `Bearer ${token}`,
                    "Content-Type": "application/json"
                }
            }
        );


        /*
            Token expired / invalid.
        */

        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                `Dashboard request failed: ${response.status}`
            );

        }


        const data = await response.json();


        console.log(
            "Dashboard API response:",
            data
        );


        if (!data.success) {

            console.warn(
                data.message || "Dashboard data unavailable."
            );

            return;

        }


        updateDashboard(data);


    } catch (error) {

        console.error(
            "Could not load dashboard:",
            error
        );

    }

}


/* =========================================
   UPDATE DASHBOARD
========================================= */

function updateDashboard(data) {

    const customers =
        data.customers || {};

    const products =
        data.products || {};

    const orders =
        data.orders || {};

    const sales =
        data.sales || {};

    const business =
        data.business || {};


    /*
        -------------------------------
        BUSINESS
        -------------------------------
    */

    updateText(
        "dashboardBusinessName",
        business.business_name || "Business"
    );


    /*
        -------------------------------
        CUSTOMERS
        -------------------------------
    */

    updateText(
        "dashboardCustomers",
        formatNumber(
            customers.total_customers || 0
        )
    );


    /*
        -------------------------------
        PRODUCTS
        -------------------------------
    */

    updateText(
        "dashboardProducts",
        formatNumber(
            products.total_products || 0
        )
    );


    updateText(
        "dashboardLowStock",
        `${products.low_stock_products || 0} low stock`
    );


    /*
        -------------------------------
        ORDERS
        -------------------------------
    */

    const totalOrders =
        orders.total_orders || 0;


    updateText(
        "dashboardOrders",
        formatNumber(totalOrders)
    );


    /*
        -------------------------------
        REVENUE
        -------------------------------
    */

    updateText(
        "dashboardRevenue",
        formatCurrency(
            sales.paid_revenue || 0
        )
    );


    /*
        -------------------------------
        ORDER STATUS
        -------------------------------
    */

    const pending =
        orders.pending_orders || 0;

    const processing =
        orders.processing_orders || 0;

    const shipped =
        orders.confirmed_orders || 0;

    const delivered =
        orders.completed_orders || 0;


    updateText(
        "pendingOrders",
        pending
    );


    updateText(
        "processingOrders",
        processing
    );


    updateText(
        "shippedOrders",
        shipped
    );


    updateText(
        "deliveredOrders",
        delivered
    );


    /*
        -------------------------------
        ORDER PROGRESS BARS
        -------------------------------
    */

    updateProgressBar(
        "pendingOrdersBar",
        pending,
        totalOrders
    );


    updateProgressBar(
        "processingOrdersBar",
        processing,
        totalOrders
    );


    updateProgressBar(
        "shippedOrdersBar",
        shipped,
        totalOrders
    );


    updateProgressBar(
        "deliveredOrdersBar",
        delivered,
        totalOrders
    );

}


/* =========================================
   UPDATE TEXT
========================================= */

function updateText(elementId, value) {

    const element =
        document.getElementById(elementId);


    if (!element) {
        return;
    }


    element.textContent = value;

}


/* =========================================
   UPDATE PROGRESS BAR
========================================= */

function updateProgressBar(
    elementId,
    value,
    total
) {

    const element =
        document.getElementById(elementId);


    if (!element) {
        return;
    }


    if (!total || total <= 0) {

        element.style.width = "0%";

        return;

    }


    let percentage =
        (Number(value) / Number(total)) * 100;


    /*
        Keep the bar between 0 and 100.
    */

    percentage =
        Math.max(
            0,
            Math.min(100, percentage)
        );


    element.style.width =
        `${percentage}%`;

}


/* =========================================
   NUMBER FORMAT
========================================= */

function formatNumber(value) {

    return Number(value || 0)
        .toLocaleString("en-IN");

}


/* =========================================
   CURRENCY FORMAT
========================================= */

function formatCurrency(value) {

    const amount =
        Number(value || 0);


    return amount.toLocaleString(
        "en-IN", {
            style: "currency",
            currency: "INR",
            maximumFractionDigits: 2
        }
    );

}


/* =========================================
   LOGOUT
========================================= */

function initializeLogout() {

    const logoutButton =
        document.querySelector(".logout");


    if (!logoutButton) {
        return;
    }


    logoutButton.addEventListener(
        "click",
        (event) => {

            event.preventDefault();

            logoutUser();

        }
    );

}


function logoutUser() {

    localStorage.removeItem("access_token");

    localStorage.removeItem("refresh_token");

    localStorage.removeItem("current_user");


    window.location.href =
        "login.html";

}