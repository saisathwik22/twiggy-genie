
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

        await Promise.all([
            loadCart(),
            loadRestaurants()
        ]);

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



// RESTAURANT DISCOVERY

async function loadRestaurants() {
    const message = document.getElementById("restaurantMessage");
    const grid = document.getElementById("restaurantGrid");
    const count = document.getElementById("restaurantCount");

    message.textContent = "Finding restaurants for you...";
    grid.innerHTML = "";
    count.textContent = "Loading...";

    try {
        const params = new URLSearchParams();

        if (currentUser.city) {
            params.set("city", currentUser.city);
        }

        params.set("diet", currentUser.diet || "veg");

        let allergens = [];
        try {
            allergens = Array.isArray(currentUser.allergens)
                ? currentUser.allergens
                : JSON.parse(currentUser.allergens || "[]");
        } catch {
            allergens = [];
        }

        if (allergens.length > 0) {
            params.set("allergens", allergens.join(","));
        }

        const cuisine = document.getElementById("cuisineFilter").value.trim();
        const maxPrice = document.getElementById("priceFilter").value;
        const minRating = document.getElementById("ratingFilter").value;

        if (cuisine) params.set("cuisine", cuisine);
        if (maxPrice) params.set("max_price", maxPrice);
        if (minRating) params.set("min_rating", minRating);

        const result = await apiRequest(
            `/api/restaurants?${params.toString()}`
        );

        const restaurants = result.restaurants || [];

        count.textContent = `${restaurants.length} found`;

        if (restaurants.length === 0) {
            message.textContent =
                "No matching restaurants found. Try changing your filters.";
            return;
        }

        message.textContent = "";

        grid.innerHTML = restaurants.map(restaurant => {
            const isOpen = restaurant.is_open;

            return `
                <article class="restaurant-card">
                    <div class="restaurant-card-top">
                        <div>
                            <h3>${escapeHTML(restaurant.name)}</h3>
                            <p class="restaurant-cuisine">
                                ${escapeHTML(restaurant.cuisine)}
                                · ${escapeHTML(restaurant.city)}
                            </p>
                        </div>

                        <span class="restaurant-rating">
                            ★ ${Number(restaurant.rating).toFixed(1)}
                        </span>
                    </div>

                    <div class="restaurant-meta">
                        <span>${escapeHTML(restaurant.price_band)} price</span>
                        <span>
                            ${restaurant.matching_dish_count} matching dishes
                        </span>
                    </div>

                    <div class="restaurant-card-bottom">
                        <div class="restaurant-price">
                            From ₹${Number(restaurant.lowest_dish_price).toFixed(0)}
                            <small>Starting dish price</small>
                            <small class="${isOpen ? "restaurant-open" : "restaurant-closed"}">
                                ${isOpen ? "● Open now" : "● Currently closed"}
                            </small>
                        </div>

                        <button
                            class="view-menu-btn"
                            data-restaurant-id="${escapeHTML(restaurant.id)}"
                            ${!isOpen ? "disabled" : ""}
                        >
                            View menu →
                        </button>
                    </div>
                </article>
            `;
        }).join("");

    } catch (error) {
        count.textContent = "Unavailable";
        message.textContent =
            `Could not load restaurants: ${error.message}`;
    }
}

// Apply filters when the user clicks Find food.
document.getElementById("searchRestaurantsBtn")
    .addEventListener("click", loadRestaurants);



    // RESTAURANT MENU

const restaurantGrid = document.getElementById("restaurantGrid");
const menuSection = document.getElementById("menuSection");

restaurantGrid.addEventListener("click", async (event) => {
    const button = event.target.closest(".view-menu-btn");

    if (!button || button.disabled) return;

    const restaurantId = button.dataset.restaurantId;

    await loadRestaurantMenu(restaurantId);
});

async function loadRestaurantMenu(restaurantId) {
    const menuMessage = document.getElementById("menuMessage");
    const menuGrid = document.getElementById("menuGrid");

    menuSection.classList.remove("hidden");

    document.querySelector(".discovery-heading").classList.add("hidden");
    document.querySelector(".restaurant-filters").classList.add("hidden");
    document.getElementById("restaurantMessage").classList.add("hidden");
    restaurantGrid.classList.add("hidden");

    menuMessage.textContent = "Loading menu...";
    menuGrid.innerHTML = "";

    try {
        const params = new URLSearchParams();

        params.set("diet", currentUser.diet || "veg");

        let allergens = [];

        try {
            allergens = Array.isArray(currentUser.allergens)
                ? currentUser.allergens
                : JSON.parse(currentUser.allergens || "[]");
        } catch {
            allergens = [];
        }

        if (allergens.length > 0) {
            params.set("allergens", allergens.join(","));
        }

        const result = await apiRequest(
            `/api/restaurants/${encodeURIComponent(restaurantId)}/menu?${params.toString()}`
        );

        const restaurant = result.restaurant;

        document.getElementById("menuRestaurantName").textContent =
            restaurant.name;

        document.getElementById("menuRestaurantInfo").textContent =
            `${restaurant.cuisine} · ${restaurant.city} · ★ ${Number(restaurant.rating).toFixed(1)}`;

        if (!restaurant.is_open) {
            menuMessage.textContent =
                "This restaurant is currently closed.";
            return;
        }

        const dishes = result.menu || [];

        if (dishes.length === 0) {
            menuMessage.textContent =
                "No dishes match your dietary preferences.";
            return;
        }

        menuMessage.textContent = `${dishes.length} dishes available`;

        menuGrid.innerHTML = dishes.map(dish => `
            <article class="menu-card">
                <h3>${escapeHTML(dish.name)}</h3>

                <div class="menu-tags">
                    <span class="menu-tag">
                        ${escapeHTML(dish.veg_type)}
                    </span>

                    <span class="menu-tag">
                        ★ ${Number(dish.rating).toFixed(1)}
                    </span>

                    <span class="menu-tag">
                        ${dish.prep_minutes} min
                    </span>

                    <span class="menu-tag">
                        Spice level ${dish.spice_level}
                    </span>

                    ${dish.jain_friendly
                        ? '<span class="menu-tag">Jain friendly</span>'
                        : ""
                    }

                    <span class="menu-tag">
                        Allergens: ${escapeHTML(
                            (dish.allergens || []).join(", ") || "None listed"
                        )}
                    </span>
                </div>

                <div class="menu-card-bottom">
                    <span class="menu-price">
                        ₹${Number(dish.price).toFixed(0)}
                    </span>

                    <button
                        class="add-to-cart-btn"
                        data-dish-id="${escapeHTML(dish.id)}"
                    >
                        + Add to cart
                    </button>
                </div>
            </article>
        `).join("");

    } catch (error) {
        menuMessage.textContent =
            `Could not load menu: ${error.message}`;
    }
}

// Return to restaurant discovery.
document.getElementById("backToRestaurantsBtn")
    .addEventListener("click", () => {
        menuSection.classList.add("hidden");

        document.querySelector(".discovery-heading").classList.remove("hidden");
        document.querySelector(".restaurant-filters").classList.remove("hidden");
        document.getElementById("restaurantMessage").classList.remove("hidden");
        restaurantGrid.classList.remove("hidden");
    });



// ADD DISH TO CART
document.getElementById("menuGrid").addEventListener("click", async (event) => {
    const button = event.target.closest(".add-to-cart-btn");

    if (!button || button.disabled) return;

    const dishId = button.dataset.dishId;

    button.disabled = true;
    button.textContent = "Adding...";

    try {
        await apiRequest("/api/cart/items", {
            method: "POST",
            body: JSON.stringify({
                dish_id: dishId,
                quantity: 1
            }),
        });

        await loadCart();

        button.textContent = "✓ Added";
        document.getElementById("menuMessage").textContent =
            "Dish added to your cart successfully!";

    } catch (error) {
        button.textContent = "Try again";
        document.getElementById("menuMessage").textContent =
            `Could not add dish: ${error.message}`;
    } finally {
        button.disabled = false;
    }
});