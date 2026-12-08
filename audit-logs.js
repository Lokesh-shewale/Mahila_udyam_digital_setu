/* =========================================================
   MAHILA UDYAM SETU
   AUDIT LOGS MODULE
========================================================= */

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";

let allAuditLogs = [];


/* =========================================================
   INITIALIZE
========================================================= */

document.addEventListener("DOMContentLoaded", () => {

    if (!checkAuthentication()) {
        return;
    }

    initializeSidebar();
    initializeAuditControls();
    loadAuditLogs();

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

    const logoutBtn =
        document.getElementById("logoutBtn");

    if (logoutBtn) {

        logoutBtn.addEventListener("click", (event) => {

            event.preventDefault();

            logoutUser();

        });

    }


    const notificationButton =
        document.getElementById(
            "topNotificationButton"
        );

    if (notificationButton) {

        notificationButton.addEventListener("click", () => {

            window.location.href =
                "notifications.html";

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

function initializeAuditControls() {

    const searchInput =
        document.getElementById("auditSearch");

    const actionFilter =
        document.getElementById("auditActionFilter");

    const resourceFilter =
        document.getElementById("auditResourceFilter");

    const refreshButton =
        document.getElementById("refreshAuditLogs");


    if (searchInput) {

        searchInput.addEventListener("input", () => {

            renderAuditLogs();

        });

    }


    if (actionFilter) {

        actionFilter.addEventListener("change", () => {

            renderAuditLogs();

        });

    }


    if (resourceFilter) {

        resourceFilter.addEventListener("change", () => {

            renderAuditLogs();

        });

    }


    if (refreshButton) {

        refreshButton.addEventListener("click", () => {

            loadAuditLogs();

        });

    }

}


/* =========================================================
   LOAD AUDIT LOGS
========================================================= */

async function loadAuditLogs() {

    if (!checkAuthentication()) {
        return;
    }


    const list =
        document.getElementById("auditLogsList");

    const emptyState =
        document.getElementById("auditEmpty");


    if (list) {

        list.innerHTML = `
            <div class="audit-loading">
                <i class="fa-solid fa-spinner fa-spin"></i>
                Loading audit logs...
            </div>
        `;

    }


    if (emptyState) {

        emptyState.style.display = "none";

    }


    try {

        const response = await fetch(
            `${API_BASE_URL}/audit-logs`, {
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
                `Failed to load audit logs (${response.status})`
            );

        }


        /*
         * Backend returns:
         *
         * list[AuditLogResponse]
         */

        const data =
            await response.json();


        if (Array.isArray(data)) {

            allAuditLogs = data;

        } else {

            allAuditLogs = [];

        }


        /*
         * Backend already sorts by created_at DESC,
         * but we sort again on the frontend to keep
         * the display consistent.
         */

        sortAuditLogs();


        updateAuditStatistics();

        populateFilters();

        renderAuditLogs();


    } catch (error) {

        console.error(
            "Audit logs loading error:",
            error
        );


        allAuditLogs = [];


        updateAuditStatistics();


        if (list) {

            list.innerHTML = `
                <div class="audit-loading">
                    <i class="fa-solid fa-triangle-exclamation"></i>
                    Unable to load audit logs.
                </div>
            `;

        }


        showAuditMessage(
            "Unable to load audit logs. Please make sure the backend is running.",
            "error"
        );

    }

}


/* =========================================================
   SORT AUDIT LOGS
========================================================= */

function sortAuditLogs() {

    allAuditLogs.sort((a, b) => {

        const dateA =
            new Date(
                a.created_at || 0
            ).getTime();

        const dateB =
            new Date(
                b.created_at || 0
            ).getTime();

        return dateB - dateA;

    });

}


/* =========================================================
   UPDATE STATISTICS
========================================================= */

function updateAuditStatistics() {

    const total =
        allAuditLogs.length;


    /*
     * Count logs that have a user_id.
     */

    const userActivities =
        allAuditLogs.filter(
            log => log.user_id !== null &&
            log.user_id !== undefined
        ).length;


    /*
     * Count today's activities.
     */

    const today =
        new Date();


    const todayYear =
        today.getFullYear();

    const todayMonth =
        today.getMonth();

    const todayDate =
        today.getDate();


    const todayActivities =
        allAuditLogs.filter(log => {

            if (!log.created_at) {
                return false;
            }


            const logDate =
                new Date(log.created_at);


            return (
                logDate.getFullYear() === todayYear &&
                logDate.getMonth() === todayMonth &&
                logDate.getDate() === todayDate
            );

        }).length;


    const totalElement =
        document.getElementById(
            "totalAuditLogs"
        );


    const userElement =
        document.getElementById(
            "userAuditLogs"
        );


    const todayElement =
        document.getElementById(
            "todayAuditLogs"
        );


    const summaryElement =
        document.getElementById(
            "auditSummary"
        );


    if (totalElement) {

        totalElement.textContent =
            total;

    }


    if (userElement) {

        userElement.textContent =
            userActivities;

    }


    if (todayElement) {

        todayElement.textContent =
            todayActivities;

    }


    if (summaryElement) {

        summaryElement.textContent =
            `${total} audit log${total === 1 ? "" : "s"}`;

    }

}


/* =========================================================
   POPULATE FILTERS
========================================================= */

function populateFilters() {

    const actionFilter =
        document.getElementById(
            "auditActionFilter"
        );


    const resourceFilter =
        document.getElementById(
            "auditResourceFilter"
        );


    /*
     * Preserve current selections.
     */

    const selectedAction =
        actionFilter ?
        actionFilter.value :
        "ALL";


    const selectedResource =
        resourceFilter ?
        resourceFilter.value :
        "ALL";


    /* -----------------------------------------------------
       ACTIONS
    ----------------------------------------------------- */

    if (actionFilter) {

        const actions = [
                ...new Set(
                    allAuditLogs
                    .map(log => log.action)
                    .filter(Boolean)
                )
            ]
            .sort();


        actionFilter.innerHTML = `
            <option value="ALL">
                All Actions
            </option>
        `;


        actions.forEach(action => {

            const option =
                document.createElement("option");


            option.value =
                action;


            option.textContent =
                formatLabel(action);


            actionFilter.appendChild(option);

        });


        if (
            actions.includes(
                selectedAction
            )
        ) {

            actionFilter.value =
                selectedAction;

        } else {

            actionFilter.value =
                "ALL";

        }

    }


    /* -----------------------------------------------------
       RESOURCE TYPES
    ----------------------------------------------------- */

    if (resourceFilter) {

        const resources = [
                ...new Set(
                    allAuditLogs
                    .map(log => log.resource_type)
                    .filter(Boolean)
                )
            ]
            .sort();


        resourceFilter.innerHTML = `
            <option value="ALL">
                All Resources
            </option>
        `;


        resources.forEach(resource => {

            const option =
                document.createElement("option");


            option.value =
                resource;


            option.textContent =
                formatLabel(resource);


            resourceFilter.appendChild(option);

        });


        if (
            resources.includes(
                selectedResource
            )
        ) {

            resourceFilter.value =
                selectedResource;

        } else {

            resourceFilter.value =
                "ALL";

        }

    }

}


/* =========================================================
   FILTER AUDIT LOGS
========================================================= */

function getFilteredAuditLogs() {

    const searchInput =
        document.getElementById(
            "auditSearch"
        );


    const actionFilter =
        document.getElementById(
            "auditActionFilter"
        );


    const resourceFilter =
        document.getElementById(
            "auditResourceFilter"
        );


    const searchTerm =
        searchInput ?
        searchInput.value
        .trim()
        .toLowerCase() :
        "";


    const selectedAction =
        actionFilter ?
        actionFilter.value :
        "ALL";


    const selectedResource =
        resourceFilter ?
        resourceFilter.value :
        "ALL";


    return allAuditLogs.filter(log => {


        /* ACTION FILTER */

        if (
            selectedAction !== "ALL" &&
            log.action !== selectedAction
        ) {

            return false;

        }


        /* RESOURCE FILTER */

        if (
            selectedResource !== "ALL" &&
            log.resource_type !== selectedResource
        ) {

            return false;

        }


        /* SEARCH */

        if (searchTerm) {

            const searchableText = [

                    log.action,

                    log.resource_type,

                    log.resource_id,

                    log.description,

                    log.ip_address,

                    log.user_agent,

                    log.user_id

                ]
                .filter(
                    value =>
                    value !== null &&
                    value !== undefined
                )
                .join(" ")
                .toLowerCase();


            if (!searchableText.includes(
                    searchTerm
                )) {

                return false;

            }

        }


        return true;

    });

}


/* =========================================================
   RENDER AUDIT LOGS
========================================================= */

function renderAuditLogs() {

    const list =
        document.getElementById(
            "auditLogsList"
        );


    const emptyState =
        document.getElementById(
            "auditEmpty"
        );


    if (!list) {
        return;
    }


    const filteredLogs =
        getFilteredAuditLogs();


    list.innerHTML = "";


    if (filteredLogs.length === 0) {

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


    filteredLogs.forEach(log => {

        const card =
            createAuditLogCard(log);


        list.appendChild(card);

    });

}


/* =========================================================
   CREATE AUDIT LOG CARD
========================================================= */

function createAuditLogCard(log) {

    const card =
        document.createElement("div");


    card.className =
        "audit-log-card";


    const icon =
        getAuditIcon(
            log.action,
            log.resource_type
        );


    const action =
        formatLabel(
            log.action
        );


    const resource =
        log.resource_type ?
        formatLabel(
            log.resource_type
        ) :
        "General";


    const description =
        escapeHtml(
            log.description ||
            "No description available."
        );


    const date =
        formatAuditDate(
            log.created_at
        );


    const userId =
        log.user_id !== null &&
        log.user_id !== undefined ?
        `User #${log.user_id}` :
        "System";


    const resourceId =
        log.resource_id !== null &&
        log.resource_id !== undefined ?
        `#${log.resource_id}` :
        "—";


    const ipAddress =
        log.ip_address ?
        escapeHtml(
            log.ip_address
        ) :
        "Not available";


    card.innerHTML = `

        <div class="audit-log-icon">

            <i class="${icon}"></i>

        </div>


        <div class="audit-log-body">

            <div class="audit-log-top">

                <div>

                    <h3 class="audit-log-action">
                        ${escapeHtml(action)}
                    </h3>


                    <p class="audit-log-description">
                        ${description}
                    </p>

                </div>

            </div>


            <div class="audit-log-meta">


                <span class="audit-action-badge">

                    ${escapeHtml(action)}

                </span>


                <span class="audit-resource-badge">

                    ${escapeHtml(resource)}

                </span>


                <span class="audit-log-meta-item">

                    <i class="fa-solid fa-user"></i>

                    ${escapeHtml(userId)}

                </span>


                <span class="audit-log-meta-item">

                    <i class="fa-solid fa-link"></i>

                    ${escapeHtml(resourceId)}

                </span>


                <span class="audit-ip">

                    IP: ${ipAddress}

                </span>


            </div>

        </div>


        <div class="audit-log-right">

            <div class="audit-log-date">

                <i class="fa-regular fa-clock"></i>

                ${date}

            </div>


            <div class="audit-log-id">

                Log #${log.id}

            </div>

        </div>

    `;


    return card;

}


/* =========================================================
   AUDIT ICON
========================================================= */

function getAuditIcon(
    action,
    resourceType
) {

    const value = (
        `${action || ""} ${resourceType || ""}`
    ).toLowerCase();


    if (
        value.includes("delete") ||
        value.includes("remove")
    ) {

        return "fa-solid fa-trash";

    }


    if (
        value.includes("create") ||
        value.includes("add") ||
        value.includes("register")
    ) {

        return "fa-solid fa-plus";

    }


    if (
        value.includes("update") ||
        value.includes("edit")
    ) {

        return "fa-solid fa-pen";

    }


    if (
        value.includes("login") ||
        value.includes("logout") ||
        value.includes("auth")
    ) {

        return "fa-solid fa-right-to-bracket";

    }


    if (
        value.includes("payment")
    ) {

        return "fa-solid fa-indian-rupee-sign";

    }


    if (
        value.includes("order")
    ) {

        return "fa-solid fa-cart-shopping";

    }


    if (
        value.includes("product")
    ) {

        return "fa-solid fa-box";

    }


    if (
        value.includes("customer")
    ) {

        return "fa-solid fa-user";

    }


    if (
        value.includes("invoice")
    ) {

        return "fa-solid fa-file-invoice";

    }


    if (
        value.includes("inventory") ||
        value.includes("stock")
    ) {

        return "fa-solid fa-warehouse";

    }


    if (
        value.includes("business")
    ) {

        return "fa-solid fa-building";

    }


    if (
        value.includes("warning") ||
        value.includes("fail") ||
        value.includes("error")
    ) {

        return "fa-solid fa-triangle-exclamation";

    }


    return "fa-solid fa-clock-rotate-left";

}


/* =========================================================
   FORMAT LABEL
========================================================= */

function formatLabel(value) {

    if (
        value === null ||
        value === undefined ||
        value === ""
    ) {

        return "General";

    }


    return String(value)

    .replace(/_/g, " ")

    .replace(/-/g, " ")

    .replace(/\s+/g, " ")

    .trim()

    .replace(
        /\b\w/g,
        character =>
        character.toUpperCase()
    );

}


/* =========================================================
   FORMAT DATE
========================================================= */

function formatAuditDate(dateValue) {

    if (!dateValue) {

        return "Unknown time";

    }


    const date =
        new Date(dateValue);


    if (
        Number.isNaN(
            date.getTime()
        )
    ) {

        return String(dateValue);

    }


    return date.toLocaleString(
        "en-IN", {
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


/* =========================================================
   MESSAGE
========================================================= */

function showAuditMessage(
    message,
    type = "success"
) {

    const element =
        document.getElementById(
            "auditMessage"
        );


    if (!element) {
        return;
    }


    element.textContent =
        message;


    element.className =
        `audit-message ${type}`;


    element.style.display =
        "block";


    setTimeout(() => {

        element.style.display =
            "none";

    }, 3000);

}