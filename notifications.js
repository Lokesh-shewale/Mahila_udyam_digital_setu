/* =========================================================
   MAHILA UDYAM SETU
   NOTIFICATIONS MODULE
========================================================= */

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";

let allNotifications = [];


/* =========================================================
   INITIALIZE
========================================================= */

document.addEventListener("DOMContentLoaded", () => {

    checkAuthentication();

    initializeSidebar();

    initializeNotificationControls();

    loadNotifications();

});


/* =========================================================
   AUTHENTICATION
========================================================= */

function checkAuthentication() {

    const token = localStorage.getItem("access_token");

    if (!token) {

        window.location.href = "login.html";

        return false;

    }

    return true;
}


/* =========================================================
   API HEADERS
========================================================= */

function getHeaders() {

    const token = localStorage.getItem("access_token");

    return {

        "Authorization": `Bearer ${token}`,

        "Content-Type": "application/json"

    };

}


/* =========================================================
   SIDEBAR
========================================================= */

function initializeSidebar() {

    const logoutBtn = document.getElementById("logoutBtn");

    if (logoutBtn) {

        logoutBtn.addEventListener("click", (event) => {

            event.preventDefault();

            logoutUser();

        });

    }


    const topNotificationButton =
        document.getElementById("topNotificationButton");

    if (topNotificationButton) {

        topNotificationButton.addEventListener("click", () => {

            window.scrollTo({
                top: 0,
                behavior: "smooth"
            });

        });

    }

}


/* =========================================================
   LOGOUT
========================================================= */

function logoutUser() {

    localStorage.removeItem("access_token");

    localStorage.removeItem("refresh_token");

    localStorage.removeItem("current_user");

    window.location.href = "login.html";

}


/* =========================================================
   CONTROLS
========================================================= */

function initializeNotificationControls() {

    const searchInput =
        document.getElementById("notificationSearch");

    const filterSelect =
        document.getElementById("notificationFilter");

    const refreshButton =
        document.getElementById("refreshNotifications");


    if (searchInput) {

        searchInput.addEventListener("input", () => {

            renderNotifications();

        });

    }


    if (filterSelect) {

        filterSelect.addEventListener("change", () => {

            renderNotifications();

        });

    }


    if (refreshButton) {

        refreshButton.addEventListener("click", () => {

            loadNotifications();

        });

    }

}


/* =========================================================
   LOAD NOTIFICATIONS
========================================================= */

async function loadNotifications() {

    if (!checkAuthentication()) {
        return;
    }


    const list = document.getElementById("notificationsList");

    const emptyState =
        document.getElementById("notificationsEmpty");


    if (list) {

        list.innerHTML = `
            <div class="notifications-loading">
                <i class="fa-solid fa-spinner fa-spin"></i>
                Loading notifications...
            </div>
        `;

    }


    if (emptyState) {

        emptyState.style.display = "none";

    }


    try {

        const response = await fetch(
            `${API_BASE_URL}/notifications`, {
                method: "GET",
                headers: getHeaders()
            }
        );


        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                `Failed to load notifications (${response.status})`
            );

        }


        const data = await response.json();


        /*
         * Backend may return either:
         *
         * 1. Direct array
         * 2. Object containing notifications
         */

        if (Array.isArray(data)) {

            allNotifications = data;

        } else if (Array.isArray(data.notifications)) {

            allNotifications = data.notifications;

        } else if (Array.isArray(data.data)) {

            allNotifications = data.data;

        } else {

            allNotifications = [];

        }


        sortNotifications();

        updateNotificationStatistics();

        updateNotificationIndicators();

        renderNotifications();


    } catch (error) {

        console.error(
            "Notification loading error:",
            error
        );


        allNotifications = [];

        updateNotificationStatistics();

        updateNotificationIndicators();


        if (list) {

            list.innerHTML = `
                <div class="notifications-loading">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                    Unable to load notifications.
                </div>
            `;

        }


        showNotificationMessage(
            "Unable to load notifications. Please make sure the backend is running.",
            "error"
        );

    }

}


/* =========================================================
   SORT NOTIFICATIONS
========================================================= */

function sortNotifications() {

    allNotifications.sort((a, b) => {

        const dateA =
            new Date(a.created_at || 0).getTime();

        const dateB =
            new Date(b.created_at || 0).getTime();

        return dateB - dateA;

    });

}


/* =========================================================
   STATISTICS
========================================================= */

function updateNotificationStatistics() {

    const total =
        allNotifications.length;


    const unread =
        allNotifications.filter(
            notification => !notification.is_read
        ).length;


    const read =
        total - unread;


    const totalElement =
        document.getElementById("totalNotifications");

    const unreadElement =
        document.getElementById("unreadNotifications");

    const readElement =
        document.getElementById("readNotifications");

    const summaryElement =
        document.getElementById("notificationSummary");


    if (totalElement) {

        totalElement.textContent = total;

    }


    if (unreadElement) {

        unreadElement.textContent = unread;

    }


    if (readElement) {

        readElement.textContent = read;

    }


    if (summaryElement) {

        summaryElement.textContent =
            `${total} notification${total === 1 ? "" : "s"} • ${unread} unread`;

    }

}


/* =========================================================
   SIDEBAR / TOPBAR INDICATORS
========================================================= */

function updateNotificationIndicators() {

    const unread =
        allNotifications.filter(
            notification => !notification.is_read
        ).length;


    const sidebarBadge =
        document.getElementById(
            "sidebarNotificationBadge"
        );


    const topDot =
        document.getElementById(
            "topNotificationDot"
        );


    if (sidebarBadge) {

        if (unread > 0) {

            sidebarBadge.textContent =
                unread > 99 ? "99+" : unread;

            sidebarBadge.style.display =
                "flex";

        } else {

            sidebarBadge.style.display =
                "none";

        }

    }


    if (topDot) {

        topDot.style.display =
            unread > 0 ? "block" : "none";

    }

}


/* =========================================================
   FILTER + SEARCH
========================================================= */

function getFilteredNotifications() {

    const searchInput =
        document.getElementById(
            "notificationSearch"
        );


    const filterSelect =
        document.getElementById(
            "notificationFilter"
        );


    const searchTerm =
        searchInput ?
        searchInput.value.trim().toLowerCase() :
        "";


    const filter =
        filterSelect ?
        filterSelect.value :
        "ALL";


    return allNotifications.filter(
        notification => {


            /* FILTER */

            if (
                filter === "UNREAD" &&
                notification.is_read
            ) {

                return false;

            }


            if (
                filter === "READ" &&
                !notification.is_read
            ) {

                return false;

            }


            /* SEARCH */

            if (searchTerm) {

                const searchableText = [

                        notification.title,

                        notification.message,

                        notification.notification_type,

                        notification.reference_type

                    ]
                    .filter(Boolean)
                    .join(" ")
                    .toLowerCase();


                if (!searchableText.includes(
                        searchTerm
                    )) {

                    return false;

                }

            }


            return true;

        }
    );

}


/* =========================================================
   RENDER NOTIFICATIONS
========================================================= */

function renderNotifications() {

    const list =
        document.getElementById(
            "notificationsList"
        );


    const emptyState =
        document.getElementById(
            "notificationsEmpty"
        );


    if (!list) {
        return;
    }


    const filteredNotifications =
        getFilteredNotifications();


    list.innerHTML = "";


    if (filteredNotifications.length === 0) {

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


    filteredNotifications.forEach(
        notification => {

            const card =
                createNotificationCard(
                    notification
                );


            list.appendChild(card);

        }
    );

}


/* =========================================================
   CREATE NOTIFICATION CARD
========================================================= */

function createNotificationCard(notification) {

    const card =
        document.createElement("div");


    const isUnread = !notification.is_read;


    card.className =
        `notification-card ${isUnread ? "unread" : "read"}`;


    const icon =
        getNotificationIcon(
            notification.notification_type
        );


    const type =
        formatNotificationType(
            notification.notification_type
        );


    const date =
        formatNotificationDate(
            notification.created_at
        );


    const title =
        escapeHtml(
            notification.title || "Notification"
        );


    const message =
        escapeHtml(
            notification.message || ""
        );


    card.innerHTML = `

        <div class="notification-icon">
            <i class="${icon}"></i>
        </div>


        <div class="notification-body">

            <div class="notification-top">

                <h3 class="notification-title">
                    ${title}
                </h3>

            </div>


            <p class="notification-message-text">
                ${message}
            </p>


            <div class="notification-meta">

                <span class="notification-type">
                    ${escapeHtml(type)}
                </span>


                <span class="notification-time">

                    <i class="fa-regular fa-clock"></i>

                    ${date}

                </span>


                ${
                    notification.reference_type
                        ? `
                            <span>
                                ${escapeHtml(
                                    notification.reference_type
                                )}
                                ${
                                    notification.reference_id
                                        ? ` #${notification.reference_id}`
                                        : ""
                                }
                            </span>
                          `
                        : ""
                }

            </div>

        </div>


        <div class="notification-card-action">

            ${
                isUnread
                    ? `
                        <button
                            class="mark-read-btn"
                            data-id="${notification.id}">

                            <i class="fa-solid fa-check"></i>

                            Mark as read

                        </button>
                      `
                    : `
                        <span class="read-label">

                            <i class="fa-solid fa-check-double"></i>

                            Read

                        </span>
                      `
            }

        </div>

    `;


    const markReadButton =
        card.querySelector(
            ".mark-read-btn"
        );


    if (markReadButton) {

        markReadButton.addEventListener(
            "click",
            () => {

                markNotificationAsRead(
                    notification.id
                );

            }
        );

    }


    return card;

}


/* =========================================================
   MARK NOTIFICATION AS READ
========================================================= */

async function markNotificationAsRead(
    notificationId
) {

    try {

        const response = await fetch(

            `${API_BASE_URL}/notifications/${notificationId}/read`,

            {
                method: "PUT",

                headers: getHeaders()
            }

        );


        if (response.status === 401) {

            logoutUser();

            return;

        }


        if (!response.ok) {

            throw new Error(
                `Failed to mark notification as read (${response.status})`
            );

        }


        /*
         * Update local notification immediately.
         */

        const notification =
            allNotifications.find(
                item =>
                    Number(item.id) ===
                    Number(notificationId)
            );


        if (notification) {

            notification.is_read = true;

        }


        updateNotificationStatistics();

        updateNotificationIndicators();

        renderNotifications();


        showNotificationMessage(
            "Notification marked as read.",
            "success"
        );


    } catch (error) {

        console.error(
            "Mark as read error:",
            error
        );


        showNotificationMessage(
            "Unable to mark the notification as read.",
            "error"
        );

    }

}


/* =========================================================
   NOTIFICATION ICON
========================================================= */

function getNotificationIcon(type) {

    const normalizedType =
        String(type || "")
            .toLowerCase();


    if (
        normalizedType.includes("order")
    ) {

        return "fa-solid fa-cart-shopping";

    }


    if (
        normalizedType.includes("payment")
    ) {

        return "fa-solid fa-indian-rupee-sign";

    }


    if (
        normalizedType.includes("invoice")
    ) {

        return "fa-solid fa-file-invoice";

    }


    if (
        normalizedType.includes("product")
    ) {

        return "fa-solid fa-box";

    }


    if (
        normalizedType.includes("inventory") ||
        normalizedType.includes("stock")
    ) {

        return "fa-solid fa-warehouse";

    }


    if (
        normalizedType.includes("customer")
    ) {

        return "fa-solid fa-user";

    }


    if (
        normalizedType.includes("business")
    ) {

        return "fa-solid fa-building";

    }


    if (
        normalizedType.includes("warning") ||
        normalizedType.includes("alert")
    ) {

        return "fa-solid fa-triangle-exclamation";

    }


    return "fa-solid fa-bell";

}


/* =========================================================
   FORMAT NOTIFICATION TYPE
========================================================= */

function formatNotificationType(type) {

    if (!type) {

        return "GENERAL";

    }


    return String(type)
        .replace(/_/g, " ")
        .replace(/-/g, " ")
        .replace(/\s+/g, " ")
        .trim()
        .toUpperCase();

}


/* =========================================================
   FORMAT DATE / TIME
========================================================= */

function formatNotificationDate(dateValue) {

    if (!dateValue) {

        return "Unknown time";

    }


    const date =
        new Date(dateValue);


    if (Number.isNaN(date.getTime())) {

        return String(dateValue);

    }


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


/* =========================================================
   HTML ESCAPE
========================================================= */

function escapeHtml(value) {

    return String(value)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");

}


/* =========================================================
   MESSAGE
========================================================= */

function showNotificationMessage(
    message,
    type = "success"
) {

    const element =
        document.getElementById(
            "notificationMessage"
        );


    if (!element) {
        return;
    }


    element.textContent =
        message;


    element.className =
        `notification-message ${type}`;


    element.style.display =
        "block";


    setTimeout(() => {

        element.style.display =
            "none";

    }, 3000);

}