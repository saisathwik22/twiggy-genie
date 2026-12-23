
const API_BASE = "";

let authMode = "login";
let authToken = null;
let currentUser = null;

const authScreen = document.getElementById("authScreen");
const appShell = document.getElementById("appShell");
const authForm = document.getElementById("authForm");
const authError = document.getElementById("authError");
const authSubmit = document.getElementById("authSubmit");

const loginTab = document.getElementById("loginTab");
const signupTab = document.getElementById("signupTab");
const nameField = document.getElementById("nameField");
const signupFields = document.getElementById("signupFields");

function setAuthMode(mode) {
    authMode = mode;

    const isSignup = mode === "signup";

    loginTab.classList.toggle("active", !isSignup);
    signupTab.classList.toggle("active", isSignup);

    nameField.classList.toggle("hidden", !isSignup);
    signupFields.classList.toggle("hidden", !isSignup);

    document.getElementById("name").required = isSignup;
    document.getElementById("city").required = isSignup;

    authSubmit.textContent = isSignup ? "Create account" : "Login";
    document.getElementById("password").autocomplete =
        isSignup ? "new-password" : "current-password";

    authError.textContent = "";
}

loginTab.addEventListener("click", () => setAuthMode("login"));
signupTab.addEventListener("click", () => setAuthMode("signup"));

async function apiRequest(path, options = {}) {
    const headers = {
        "Content-Type": "application/json",
        ...(options.headers || {}),
    };

    if (authToken) {
        headers.Authorization = `Bearer ${authToken}`;
    }

    const response = await fetch(`${API_BASE}${path}`, {
        ...options,
        headers,
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(data.detail || "Something went wrong.");
    }

    return data;
}

authForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    authError.textContent = "";
    authSubmit.disabled = true;
    authSubmit.textContent = "Please wait...";

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    try {
        let result;

        if (authMode === "signup") {
            const allergens = document.getElementById("allergens")
                .value
                .split(",")
                .map(item => item.trim())
                .filter(Boolean);

            const budgetValue = Number(
                document.getElementById("budget").value
            );

            if (!Number.isFinite(budgetValue) || budgetValue < 0) {
                throw new Error("Enter a valid non-negative budget.");
            }

            result = await apiRequest("/api/signup", {
                method: "POST",
                body: JSON.stringify({
                    name: document.getElementById("name").value.trim(),
                    email,
                    password,
                    city: document.getElementById("city").value.trim(),
                    diet: document.getElementById("diet").value,
                    allergens,
                    budget: budgetValue,
                    address: document.getElementById("address").value.trim() || null,
                }),
            });
        } else {
            result = await apiRequest("/api/login", {
                method: "POST",
                body: JSON.stringify({ email, password }),
            });
        }

        authToken = result.token;
        currentUser = result.user;

        showApplication();

        await loadCart();
    } catch (error) {
        authError.textContent = error.message;
    } finally {
        authSubmit.disabled = false;
        authSubmit.textContent =
            authMode === "signup" ? "Create account" : "Login";
    }
});

function showApplication() {
    authScreen.classList.add("hidden");
    appShell.classList.remove("hidden");

    document.getElementById("sidebarUserName").textContent =
        currentUser.name;

    document.getElementById("sidebarUserCity").textContent =
        currentUser.city;

    document.getElementById("cartBudget").textContent =
        `Your default budget: ₹${currentUser.budget}`;
}

function logout() {
    authToken = null;
    currentUser = null;

    appShell.classList.add("hidden");
    authScreen.classList.remove("hidden");

    authForm.reset();
    setAuthMode("login");
}

document.getElementById("logoutBtn").addEventListener("click", logout);

async function loadCart() {
    try {
        const cart = await apiRequest("/api/cart");
        renderCart(cart);
    } catch (error) {
        console.error("Could not load cart:", error.message);
    }
}

function renderCart(cart) {
    const cartContent = document.getElementById("cartContent");
    const cartTotal = document.getElementById("cartTotal");

    const items = cart.items || [];

    if (items.length === 0) {
        cartContent.innerHTML = `
            <div class="empty-cart">
                <span>🛍️</span>
                <h3>Your cart is empty</h3>
                <p>Your selected dishes will appear here.</p>
            </div>
        `;
    } else {
        cartContent.innerHTML = items.map(item => `
            <div class="cart-item">
                <div class="cart-item-info">
                    <strong>${escapeHTML(item.dish_name)}</strong>
                    <small>
                        ${item.quantity} × ₹${Number(item.unit_price).toFixed(2)}
                    </small>
                </div>
                <strong>₹${Number(item.subtotal).toFixed(2)}</strong>
            </div>
        `).join("");
    }

    cartTotal.textContent = `₹${Number(cart.total || 0).toFixed(2)}`;
}

function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;",
    })[character]);
}

setAuthMode("login");



// THEME MANAGEMENT

const themeToggle = document.getElementById("themeToggle");
const themeIcon = document.getElementById("themeIcon");
const themeLabel = document.getElementById("themeLabel");

function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;

    const isDark = theme === "dark";

    themeIcon.textContent = isDark ? "🌙" : "☀️";
    themeLabel.textContent = isDark ? "Dark mode" : "Light mode";

    localStorage.setItem("twiggy-theme", theme);
}

// Load saved theme, default to light mode.
const savedTheme = localStorage.getItem("twiggy-theme") || "light";
applyTheme(savedTheme);

// Switch theme when clicked.
themeToggle.addEventListener("click", () => {
    const currentTheme = document.documentElement.dataset.theme;
    const nextTheme = currentTheme === "dark" ? "light" : "dark";

    applyTheme(nextTheme);
});
