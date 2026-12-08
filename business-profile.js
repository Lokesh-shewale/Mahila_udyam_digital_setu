/* =========================================
   MAHILA UDYAM SETU
   BUSINESS PROFILE JAVASCRIPT
========================================= */

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";


document.addEventListener("DOMContentLoaded", () => {

    initializeBusinessProfile();

});


/* =========================================
   INITIALIZE
========================================= */

async function initializeBusinessProfile() {

    const token =
        localStorage.getItem("access_token");


    if (!token) {

        window.location.href = "login.html";

        return;

    }


    initializeMobileSidebar();

    initializeLogout();

    initializeCreateBusinessForm();

    await loadBusinessProfile(token);

}


/* =========================================
   LOAD BUSINESS PROFILE
========================================= */

async function loadBusinessProfile(token) {

    try {

        const response = await fetch(
            `${API_BASE_URL}/business/me`, {
                method: "GET",

                headers: {
                    "Authorization": `Bearer ${token}`,
                    "Content-Type": "application/json"
                }
            }
        );


        /* =====================================
           UNAUTHORIZED
        ===================================== */

        if (response.status === 401) {

            logoutUser();

            return;

        }


        /* =====================================
           BUSINESS DOES NOT EXIST
        ===================================== */

        if (response.status === 404) {

            showCreateBusinessForm();

            return;

        }


        /* =====================================
           OTHER API ERROR
        ===================================== */

        if (!response.ok) {

            throw new Error(
                `Business profile request failed: ${response.status}`
            );

        }


        const business =
            await response.json();


        console.log(
            "Business Profile API response:",
            business
        );


        showBusinessProfile();

        updateBusinessProfile(business);


    } catch (error) {

        console.error(
            "Could not load business profile:",
            error
        );


        showMessage(
            "Unable to load business profile.",
            "error"
        );

    }

}


/* =========================================
   SHOW EXISTING BUSINESS PROFILE
========================================= */

function showBusinessProfile() {

    const createCard =
        document.getElementById("createBusinessCard");

    const profileView =
        document.getElementById("businessProfileView");


    if (createCard) {

        createCard.style.display = "none";

    }


    if (profileView) {

        profileView.style.display = "block";

    }

}


/* =========================================
   SHOW CREATE BUSINESS FORM
========================================= */

function showCreateBusinessForm() {

    const createCard =
        document.getElementById("createBusinessCard");

    const profileView =
        document.getElementById("businessProfileView");


    if (createCard) {

        createCard.style.display = "block";

    }


    if (profileView) {

        profileView.style.display = "none";

    }


    const message =
        document.getElementById("profileMessage");


    if (message) {

        message.style.display = "none";

    }

}


/* =========================================
   CREATE BUSINESS FORM
========================================= */

function initializeCreateBusinessForm() {

    const form =
        document.getElementById("createBusinessForm");


    if (!form) {
        return;
    }


    form.addEventListener(
        "submit",
        async(event) => {

            event.preventDefault();

            await createBusiness();

        }
    );

}


/* =========================================
   CREATE BUSINESS
========================================= */

async function createBusiness() {

    const token =
        localStorage.getItem("access_token");


    if (!token) {

        window.location.href = "login.html";

        return;

    }


    const createButton =
        document.getElementById("createBusinessBtn");


    const businessData = {

        business_name: getInputValue("businessNameInput"),

        business_type: getInputValue("businessTypeInput"),

        category: getInputValue("categoryInput"),

        msme_registration: getInputValue("msmeRegistrationInput"),

        contact_number: getInputValue("contactNumberInput"),

        email: getInputValue("businessEmailInput"),

        city: getInputValue("cityInput"),

        state: getInputValue("stateInput"),

        pincode: getInputValue("pincodeInput"),

        address: getInputValue("addressInput")

    };


    /* =====================================
       BASIC VALIDATION
    ===================================== */

    if (!businessData.business_name ||
        businessData.business_name.length < 2
    ) {

        showMessage(
            "Please enter a valid business name.",
            "error"
        );

        return;

    }


    if (!businessData.business_type ||
        businessData.business_type.length < 2
    ) {

        showMessage(
            "Please enter a valid business type.",
            "error"
        );

        return;

    }


    /* =====================================
       DISABLE BUTTON
    ===================================== */

    if (createButton) {

        createButton.disabled = true;

        createButton.innerHTML =
            `<i class="fa-solid fa-spinner fa-spin"></i>
             Creating Business...`;

    }


    try {

        const response = await fetch(
            `${API_BASE_URL}/business`, {
                method: "POST",

                headers: {
                    "Authorization": `Bearer ${token}`,
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(businessData)

            }
        );


        /* =====================================
           UNAUTHORIZED
        ===================================== */

        if (response.status === 401) {

            logoutUser();

            return;

        }


        const result =
            await response.json();


        /* =====================================
           BUSINESS ALREADY EXISTS
        ===================================== */

        if (response.status === 409) {

            showMessage(
                "A business profile already exists for this account.",
                "error"
            );

            await loadBusinessProfile(token);

            return;

        }


        /* =====================================
           OTHER ERROR
        ===================================== */

        if (!response.ok) {

            let errorMessage =
                "Unable to create business profile.";

            if (result && result.detail) {

                errorMessage =
                    Array.isArray(result.detail) ?
                    result.detail
                    .map(error => error.msg)
                    .join(", ") :
                    result.detail;

            }


            throw new Error(errorMessage);

        }


        /* =====================================
           SUCCESS
        ===================================== */

        console.log(
            "Business created successfully:",
            result
        );


        showMessage(
            "Business profile created successfully.",
            "success"
        );


        showBusinessProfile();

        updateBusinessProfile(result);


    } catch (error) {

        console.error(
            "Create business error:",
            error
        );


        showMessage(
            error.message ||
            "Unable to create business profile.",
            "error"
        );

    } finally {

        if (createButton) {

            createButton.disabled = false;

            createButton.innerHTML =
                `<i class="fa-solid fa-plus"></i>
                 Create Business Profile`;

        }

    }

}


/* =========================================
   GET INPUT VALUE
========================================= */

function getInputValue(elementId) {

    const element =
        document.getElementById(elementId);


    if (!element) {
        return "";
    }


    return element.value.trim();

}


/* =========================================
   UPDATE PAGE
========================================= */

function updateBusinessProfile(business) {

    updateText(
        "businessNameHeader",
        business.business_name || "Business"
    );


    updateText(
        "businessTypeHeader",
        business.business_type || "Business"
    );


    updateText(
        "profileStatus",
        business.profile_status || "UNKNOWN"
    );


    updateText(
        "businessName",
        business.business_name
    );


    updateText(
        "businessType",
        business.business_type
    );


    updateText(
        "businessCategory",
        business.category
    );


    updateText(
        "msmeRegistration",
        business.msme_registration
    );


    updateText(
        "contactNumber",
        business.contact_number
    );


    updateText(
        "businessEmail",
        business.email
    );


    updateText(
        "businessAddress",
        business.address
    );


    const location = [
            business.city,
            business.state,
            business.pincode
        ]
        .filter(Boolean)
        .join(", ");


    updateText(
        "businessLocation",
        location
    );


    /*
        Business name in top-right profile.
    */

    updateText(
        "profileBusinessName",
        business.business_name || "Business"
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


    element.textContent =
        value || "Not provided";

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


/* =========================================
   MESSAGE
========================================= */

function showMessage(message, type) {

    const element =
        document.getElementById("profileMessage");


    if (!element) {
        return;
    }


    element.textContent = message;

    element.style.display = "block";


    if (type === "success") {

        element.style.background = "#ecfdf5";
        element.style.color = "#047857";

    } else {

        element.style.background = "#fff1f2";
        element.style.color = "#be123c";

    }

}