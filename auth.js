/* =========================================
   MAHILA UDYAM SETU
   AUTHENTICATION JAVASCRIPT
========================================= */


/*
    BACKEND URL

    Your FastAPI backend should normally run at:

    http://127.0.0.1:8000

    If you run it on another port, change this.
*/

const API_BASE_URL = "http://127.0.0.1:8000/api/v1";


/* =========================================
   HELPER FUNCTIONS
========================================= */


/*
    Get an element safely
*/

function getElement(id) {

    return document.getElementById(id);

}


/*
    Show an error message
*/

function showError(elementId, message) {

    const element = getElement(elementId);

    if (!element) {
        return;
    }

    element.textContent = message;

    element.style.display = "block";

}


/*
    Hide an error message
*/

function hideError(elementId) {

    const element = getElement(elementId);

    if (!element) {
        return;
    }

    element.textContent = "";

    element.style.display = "none";

}


/*
    Show general form message
*/

function showFormMessage(elementId, message) {

    const element = getElement(elementId);

    if (!element) {
        return;
    }

    const textElement = element.querySelector("span");

    if (textElement && message) {

        textElement.textContent = message;

    }

    element.style.display = "flex";

}


/*
    Hide general form message
*/

function hideFormMessage(elementId) {

    const element = getElement(elementId);

    if (!element) {
        return;
    }

    element.style.display = "none";

}


/*
    Set loading state on button
*/

function setButtonLoading(
    buttonId,
    textId,
    iconId,
    loaderId,
    loading,
    normalText
) {

    const button = getElement(buttonId);
    const text = getElement(textId);
    const icon = getElement(iconId);
    const loader = getElement(loaderId);


    if (!button) {
        return;
    }


    button.disabled = loading;


    if (text) {

        text.textContent =
            loading ?
            "Please wait..." :
            normalText;

    }


    if (icon) {

        icon.style.display =
            loading ?
            "none" :
            "inline-block";

    }


    if (loader) {

        loader.style.display =
            loading ?
            "block" :
            "none";

    }

}


/*
    Convert backend error into readable text
*/

async function getApiError(response) {

    try {

        const data = await response.json();

        if (data.detail) {

            if (Array.isArray(data.detail)) {

                return data.detail
                    .map(error => {

                        if (typeof error === "string") {
                            return error;
                        }

                        return error.msg || "Invalid input";

                    })
                    .join(", ");

            }

            return data.detail;

        }

    } catch (error) {

        console.error(
            "Could not read API error:",
            error
        );

    }


    return `Request failed with status ${response.status}`;

}


/* =========================================
   PASSWORD SHOW / HIDE
========================================= */


/*
    Login password
*/

const passwordToggle =
    getElement("passwordToggle");

const passwordInput =
    getElement("password");

const passwordIcon =
    getElement("passwordIcon");


if (
    passwordToggle &&
    passwordInput &&
    passwordIcon
) {

    passwordToggle.addEventListener(
        "click",
        () => {

            if (
                passwordInput.type ===
                "password"
            ) {

                passwordInput.type =
                    "text";

                passwordIcon.className =
                    "fa-regular fa-eye-slash";

            } else {

                passwordInput.type =
                    "password";

                passwordIcon.className =
                    "fa-regular fa-eye";

            }

        }
    );

}


/*
    Register password
*/

const registerPasswordToggle =
    getElement("registerPasswordToggle");

const registerPassword =
    getElement("registerPassword");

const registerPasswordIcon =
    getElement("registerPasswordIcon");


if (
    registerPasswordToggle &&
    registerPassword &&
    registerPasswordIcon
) {

    registerPasswordToggle.addEventListener(
        "click",
        () => {

            if (
                registerPassword.type ===
                "password"
            ) {

                registerPassword.type =
                    "text";

                registerPasswordIcon.className =
                    "fa-regular fa-eye-slash";

            } else {

                registerPassword.type =
                    "password";

                registerPasswordIcon.className =
                    "fa-regular fa-eye";

            }

        }
    );

}


/*
    Confirm password
*/

const confirmPasswordToggle =
    getElement("confirmPasswordToggle");

const confirmPassword =
    getElement("confirmPassword");

const confirmPasswordIcon =
    getElement("confirmPasswordIcon");


if (
    confirmPasswordToggle &&
    confirmPassword &&
    confirmPasswordIcon
) {

    confirmPasswordToggle.addEventListener(
        "click",
        () => {

            if (
                confirmPassword.type ===
                "password"
            ) {

                confirmPassword.type =
                    "text";

                confirmPasswordIcon.className =
                    "fa-regular fa-eye-slash";

            } else {

                confirmPassword.type =
                    "password";

                confirmPasswordIcon.className =
                    "fa-regular fa-eye";

            }

        }
    );

}


/* =========================================
   PASSWORD STRENGTH
========================================= */

if (registerPassword) {

    registerPassword.addEventListener(
        "input",
        () => {

            updatePasswordStrength(
                registerPassword.value
            );

        }
    );

}


function updatePasswordStrength(password) {

    const bars =
        document.querySelectorAll(
            ".strength-bars span"
        );

    const strengthText =
        getElement(
            "passwordStrengthText"
        );


    if (!bars.length) {
        return;
    }


    /*
        Reset bars
    */

    bars.forEach(bar => {

        bar.style.background =
            "#e5e5e5";

    });


    if (!password) {

        if (strengthText) {

            strengthText.textContent =
                "Use at least 8 characters";

        }

        return;

    }


    let score = 0;


    /*
        Length
    */

    if (password.length >= 8) {
        score++;
    }


    /*
        Lowercase
    */

    if (/[a-z]/.test(password)) {
        score++;
    }


    /*
        Uppercase / number
    */

    if (
        /[A-Z]/.test(password) ||
        /[0-9]/.test(password)
    ) {

        score++;

    }


    /*
        Special character
    */

    if (
        /[^A-Za-z0-9]/.test(password)
    ) {

        score++;

    }


    const colors = [
        "#ef4444",
        "#f97316",
        "#eab308",
        "#22c55e"
    ];


    for (
        let i = 0; i < score; i++
    ) {

        bars[i].style.background =
            colors[score - 1];

    }


    if (strengthText) {

        const labels = [
            "Very weak password",
            "Weak password",
            "Good password",
            "Strong password"
        ];

        strengthText.textContent =
            labels[score - 1] ||
            "Very weak password";

    }

}


/* =========================================
   LOGIN VALIDATION
========================================= */

function validateLogin() {

    let valid = true;


    const email =
        getElement("email");

    const password =
        getElement("password");


    hideError("emailError");
    hideError("passwordError");


    /*
        Email
    */

    if (!email.value.trim()) {

        showError(
            "emailError",
            "Please enter your email address."
        );

        valid = false;

    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/
        .test(email.value.trim())
    ) {

        showError(
            "emailError",
            "Please enter a valid email address."
        );

        valid = false;

    }


    /*
        Password
    */

    if (!password.value) {

        showError(
            "passwordError",
            "Please enter your password."
        );

        valid = false;

    }


    return valid;

}


/* =========================================
   LOGIN
========================================= */

const loginForm =
    getElement("loginForm");


if (loginForm) {

    loginForm.addEventListener(
        "submit",
        async(event) => {

            event.preventDefault();


            hideFormMessage(
                "loginError"
            );

            hideFormMessage(
                "loginSuccess"
            );


            if (!validateLogin()) {

                return;

            }


            const email =
                getElement("email")
                .value
                .trim()
                .toLowerCase();


            const password =
                getElement("password")
                .value;


            setButtonLoading(
                "loginButton",
                "loginButtonText",
                "loginButtonIcon",
                "loginLoader",
                true,
                "Login"
            );


            try {

                const response =
                    await fetch(
                        `${API_BASE_URL}/auth/login`, {
                            method: "POST",

                            headers: {
                                "Content-Type": "application/json"
                            },

                            body: JSON.stringify({

                                email: email,

                                password: password

                            })

                        }
                    );


                /*
                    Backend returned an error
                */

                if (!response.ok) {

                    const errorMessage =
                        await getApiError(
                            response
                        );

                    throw new Error(
                        errorMessage
                    );

                }


                /*
                    Read token response
                */

                const data =
                    await response.json();


                if (!data.access_token) {

                    throw new Error(
                        "Login succeeded but no access token was returned."
                    );

                }


                /*
                    Save authentication tokens
                */

                localStorage.setItem(
                    "access_token",
                    data.access_token
                );


                if (data.refresh_token) {

                    localStorage.setItem(
                        "refresh_token",
                        data.refresh_token
                    );

                }


                /*
                    Get current user
                */

                const userResponse =
                    await fetch(
                        `${API_BASE_URL}/auth/me`, {
                            method: "GET",

                            headers: {
                                "Authorization": `Bearer ${data.access_token}`
                            }

                        }
                    );


                if (userResponse.ok) {

                    const user =
                        await userResponse.json();

                    localStorage.setItem(
                        "current_user",
                        JSON.stringify(user)
                    );

                }


                /*
                    Success message
                */

                showFormMessage(
                    "loginSuccess",
                    "Login successful. Redirecting..."
                );


                /*
                    Redirect
                */

                setTimeout(() => {

                    window.location.href =
                        "dashboard.html";

                }, 700);


            } catch (error) {

                console.error(
                    "Login error:",
                    error
                );


                showFormMessage(
                    "loginError",
                    error.message ||
                    "Unable to login. Please try again."
                );


            } finally {

                setButtonLoading(
                    "loginButton",
                    "loginButtonText",
                    "loginButtonIcon",
                    "loginLoader",
                    false,
                    "Login"
                );

            }

        }
    );

}


/* =========================================
   REGISTER VALIDATION
========================================= */

function validateRegistration() {

    let valid = true;


    const fullName =
        getElement("fullName");

    const email =
        getElement("registerEmail");

    const password =
        getElement("registerPassword");

    const confirm =
        getElement("confirmPassword");

    const terms =
        getElement("terms");


    /*
        Hide previous errors
    */

    hideError("fullNameError");
    hideError("registerEmailError");
    hideError("registerPasswordError");
    hideError("confirmPasswordError");


    /*
        Full name
    */

    if (!fullName.value.trim() ||
        fullName.value.trim().length < 2
    ) {

        showError(
            "fullNameError",
            "Please enter your full name."
        );

        valid = false;

    }


    /*
        Email
    */

    if (!email.value.trim()) {

        showError(
            "registerEmailError",
            "Please enter your email address."
        );

        valid = false;

    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/
        .test(email.value.trim())
    ) {

        showError(
            "registerEmailError",
            "Please enter a valid email address."
        );

        valid = false;

    }


    /*
        Password
    */

    if (password.value.length < 8) {

        showError(
            "registerPasswordError",
            "Password must contain at least 8 characters."
        );

        valid = false;

    }


    /*
        Confirm password
    */

    if (
        confirm.value !==
        password.value
    ) {

        showError(
            "confirmPasswordError",
            "Passwords do not match."
        );

        valid = false;

    }


    /*
        Terms
    */

    if (
        terms &&
        !terms.checked
    ) {

        showFormMessage(
            "registerError",
            "Please accept the Terms & Conditions and Privacy Policy."
        );

        valid = false;

    }


    return valid;

}


/* =========================================
   REGISTER
========================================= */

const registerForm =
    getElement("registerForm");


if (registerForm) {

    registerForm.addEventListener(
        "submit",
        async(event) => {

            event.preventDefault();


            hideFormMessage(
                "registerError"
            );

            hideFormMessage(
                "registerSuccess"
            );


            if (!validateRegistration()) {

                return;

            }


            const fullName =
                getElement("fullName")
                .value
                .trim();


            const email =
                getElement("registerEmail")
                .value
                .trim()
                .toLowerCase();


            const password =
                getElement("registerPassword")
                .value;


            /*
                IMPORTANT:

                The backend requires a mobile number.

                We will add the mobile field to
                register.html next.

                For now this is intentionally
                checked here.
            */

            const mobileInput =
                getElement("mobile");


            if (!mobileInput) {

                showFormMessage(
                    "registerError",
                    "Mobile number field is required. We will add it in the next step."
                );

                return;

            }


            const mobile =
                mobileInput.value
                .trim();


            if (!/^[0-9]{10,15}$/
                .test(mobile)
            ) {

                showFormMessage(
                    "registerError",
                    "Please enter a valid mobile number."
                );

                return;

            }


            setButtonLoading(
                "registerButton",
                "registerButtonText",
                "registerButtonIcon",
                "registerLoader",
                true,
                "Create Account"
            );


            try {

                /*
                    Backend expects:

                    {
                        full_name,
                        email,
                        mobile,
                        password,
                        role
                    }
                */

                const response =
                    await fetch(
                        `${API_BASE_URL}/auth/register`, {
                            method: "POST",

                            headers: {
                                "Content-Type": "application/json"
                            },

                            body: JSON.stringify({

                                full_name: fullName,

                                email: email,

                                mobile: mobile,

                                password: password,

                                role: "BUSINESS_OWNER"

                            })

                        }
                    );


                if (!response.ok) {

                    const errorMessage =
                        await getApiError(
                            response
                        );

                    throw new Error(
                        errorMessage
                    );

                }


                const user =
                    await response.json();


                console.log(
                    "Registered user:",
                    user
                );


                showFormMessage(
                    "registerSuccess",
                    "Account created successfully. Redirecting to login..."
                );


                /*
                    Redirect to login
                */

                setTimeout(() => {

                    window.location.href =
                        "login.html";

                }, 1200);


            } catch (error) {

                console.error(
                    "Registration error:",
                    error
                );


                showFormMessage(
                    "registerError",
                    error.message ||
                    "Unable to create account. Please try again."
                );


            } finally {

                setButtonLoading(
                    "registerButton",
                    "registerButtonText",
                    "registerButtonIcon",
                    "registerLoader",
                    false,
                    "Create Account"
                );

            }

        }
    );

}


/* =========================================
   FORGOT PASSWORD
========================================= */

const forgotPassword =
    getElement("forgotPassword");


if (forgotPassword) {

    forgotPassword.addEventListener(
        "click",
        (event) => {

            event.preventDefault();


            alert(
                "Password reset is not available in the current backend."
            );

        }
    );

}


/* =========================================
   AUTO CHECK AUTHENTICATION
========================================= */


/*
    This function can be used later by
    dashboard.html and other protected pages.
*/

async function checkAuthentication() {

    const token =
        localStorage.getItem(
            "access_token"
        );


    if (!token) {

        return false;

    }


    try {

        const response =
            await fetch(
                `${API_BASE_URL}/auth/me`, {
                    headers: {
                        "Authorization": `Bearer ${token}`
                    }
                }
            );


        if (!response.ok) {

            localStorage.removeItem(
                "access_token"
            );

            localStorage.removeItem(
                "refresh_token"
            );

            localStorage.removeItem(
                "current_user"
            );

            return false;

        }


        const user =
            await response.json();


        localStorage.setItem(
            "current_user",
            JSON.stringify(user)
        );


        return true;


    } catch (error) {

        console.error(
            "Authentication check failed:",
            error
        );

        return false;

    }

}


/* =========================================
   LOGOUT
========================================= */

const logoutButton =
    document.querySelector(".logout");


if (logoutButton) {

    logoutButton.addEventListener(
        "click",
        (event) => {

            event.preventDefault();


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
    );

}