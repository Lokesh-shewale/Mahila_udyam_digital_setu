/* =========================================
   MAHILA UDYAM SETU
   VERIFICATION JAVASCRIPT
========================================= */

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";


document.addEventListener("DOMContentLoaded", () => {

    initializeVerification();

});


/* =========================================
   INITIALIZE
========================================= */

function initializeVerification() {

    const token =
        localStorage.getItem("access_token");

    if (!token) {

        window.location.href = "login.html";

        return;

    }


    initializeMobileSidebar();

    initializeLogout();

    initializeNotifications();

    initializeIdentityVerification();

    initializeMSMEVerification();

    loadCurrentUser();

}


/* =========================================
   CURRENT USER
========================================= */

function loadCurrentUser() {

    try {

        const storedUser =
            localStorage.getItem("current_user");

        if (!storedUser) {
            return;
        }

        const user =
            JSON.parse(storedUser);

        const element =
            document.getElementById("verificationUserName");

        if (element && user.full_name) {

            element.textContent =
                user.full_name;

        }

    } catch (error) {

        console.error(
            "Could not load current user:",
            error
        );

    }

}


/* =========================================
   IDENTITY VERIFICATION
========================================= */

function initializeIdentityVerification() {

    const form =
        document.getElementById("identityForm");

    if (!form) {
        return;
    }


    form.addEventListener("submit", async(event) => {

        event.preventDefault();

        const documentType =
            document.getElementById(
                "identityDocumentType"
            ).value;

        const fileInput =
            document.getElementById(
                "identityDocumentFile"
            );

        const file =
            fileInput.files[0];


        if (!documentType) {

            showMessage(
                "Please select an identity document type.",
                "error"
            );

            return;

        }


        if (!file) {

            showMessage(
                "Please select an identity document.",
                "error"
            );

            return;

        }


        if (!validateFile(file)) {
            return;
        }


        const formData =
            new FormData();

        formData.append(
            "document_type",
            documentType
        );

        formData.append(
            "document_file",
            file
        );


        await submitVerification(
            "/verification/demo/identity",
            formData,
            "identity"
        );

    });

}


/* =========================================
   MSME VERIFICATION
========================================= */

function initializeMSMEVerification() {

    const form =
        document.getElementById("msmeForm");

    if (!form) {
        return;
    }


    form.addEventListener("submit", async(event) => {

        event.preventDefault();


        const fileInput =
            document.getElementById(
                "msmeDocumentFile"
            );

        const file =
            fileInput.files[0];


        if (!file) {

            showMessage(
                "Please select an MSME certificate.",
                "error"
            );

            return;

        }


        if (!validateFile(file)) {
            return;
        }


        const formData =
            new FormData();

        formData.append(
            "document_file",
            file
        );


        await submitVerification(
            "/verification/demo/msme",
            formData,
            "msme"
        );

    });

}


/* =========================================
   SUBMIT VERIFICATION
========================================= */

async function submitVerification(
    endpoint,
    formData,
    type
) {

    const token =
        localStorage.getItem("access_token");


    const button =
        type === "identity" ?
        document.getElementById("identitySubmitBtn") :
        document.getElementById("msmeSubmitBtn");


    const originalText =
        button.innerHTML;


    button.disabled = true;

    button.innerHTML =
        '<i class="fa-solid fa-spinner fa-spin"></i> Verifying...';


    clearMessage();


    try {

        const response =
            await fetch(
                `${API_BASE_URL}${endpoint}`, {
                    method: "POST",

                    headers: {
                        "Authorization": `Bearer ${token}`
                    },

                    body: formData
                }
            );


        if (response.status === 401) {

            logoutUser();

            return;

        }


        const data =
            await response.json();


        if (!response.ok) {

            throw new Error(
                data.detail ||
                "Verification failed."
            );

        }


        if (type === "identity") {

            displayIdentityResult(data);

        } else {

            displayMSMEResult(data);

        }


        showMessage(
            "Verification completed successfully.",
            "success"
        );


    } catch (error) {

        console.error(
            "Verification error:",
            error
        );


        showMessage(
            error.message ||
            "Unable to complete verification.",
            "error"
        );


        updateStatus(
            type,
            "Verification Failed",
            "error"
        );


    } finally {

        button.disabled = false;

        button.innerHTML =
            originalText;

    }

}


/* =========================================
   IDENTITY RESULT
========================================= */

function displayIdentityResult(data) {

    document.getElementById(
        "identityResult"
    ).classList.remove("hidden");


    document.getElementById(
            "identityVerificationStatus"
        ).textContent =
        data.verification_status || "—";


    document.getElementById(
            "identityGender"
        ).textContent =
        data.gender || "—";


    document.getElementById(
            "identityEligibility"
        ).textContent =
        data.eligible_for_business_registration ?
        "Eligible" :
        "Not Eligible";


    updateStatus(
        "identity",
        data.verification_status ||
        "Verified",
        "success"
    );

}


/* =========================================
   MSME RESULT
========================================= */

function displayMSMEResult(data) {

    document.getElementById(
        "msmeResult"
    ).classList.remove("hidden");


    document.getElementById(
            "msmeVerificationStatus"
        ).textContent =
        data.verification_status || "—";


    document.getElementById(
            "msmeBusinessName"
        ).textContent =
        data.business_name || "—";


    document.getElementById(
            "msmeRegistrationNumber"
        ).textContent =
        data.registration_number || "—";


    updateStatus(
        "msme",
        data.verification_status ||
        "Verified",
        "success"
    );

}


/* =========================================
   STATUS BADGE
========================================= */

function updateStatus(
    type,
    text,
    statusClass
) {

    const element =
        document.getElementById(
            type === "identity" ?
            "identityStatus" :
            "msmeStatus"
        );


    if (!element) {
        return;
    }


    element.textContent =
        text;


    element.classList.remove(
        "pending",
        "success",
        "error"
    );


    element.classList.add(
        statusClass
    );

}


/* =========================================
   FILE VALIDATION
========================================= */

function validateFile(file) {

    const allowedTypes = [
        "application/pdf",
        "image/jpeg",
        "image/png"
    ];


    const allowedExtensions = [
        ".pdf",
        ".jpg",
        ".jpeg",
        ".png"
    ];


    const fileName =
        file.name.toLowerCase();


    const hasValidExtension =
        allowedExtensions.some(
            extension =>
            fileName.endsWith(extension)
        );


    if (!allowedTypes.includes(file.type) &&
        !hasValidExtension
    ) {

        showMessage(
            "Only PDF, JPG, JPEG and PNG files are allowed.",
            "error"
        );

        return false;

    }


    const maxSize =
        5 * 1024 * 1024;


    if (file.size > maxSize) {

        showMessage(
            "File size must not exceed 5 MB.",
            "error"
        );

        return false;

    }


    if (file.size === 0) {

        showMessage(
            "The selected file is empty.",
            "error"
        );

        return false;

    }


    return true;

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
            "verificationMessage"
        );


    if (!element) {
        return;
    }


    element.textContent =
        message;


    element.className =
        `verification-message ${type}`;

}


function clearMessage() {

    const element =
        document.getElementById(
            "verificationMessage"
        );


    if (!element) {
        return;
    }


    element.textContent = "";

    element.className =
        "verification-message hidden";

}


/* =========================================
   NOTIFICATIONS
========================================= */

function initializeNotifications() {

    const button =
        document.getElementById(
            "notificationBtn"
        );


    if (!button) {
        return;
    }


    button.addEventListener(
        "click",
        () => {

            window.location.href =
                "notifications.html";

        }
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


    if (!mobileMenu || !sidebar) {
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
        (event) => {

            if (window.innerWidth > 768) {
                return;
            }


            if (
                sidebar.classList.contains("open") &&
                !sidebar.contains(event.target) &&
                !mobileMenu.contains(event.target)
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
        document.getElementById(
            "logoutBtn"
        );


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