
const API_BASE = "";

let chatConfirmationId = null;

let authMode = "login";
let authToken = null;
let currentUser = null;
let signupLatitude = null;
let signupLongitude = null;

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

document.getElementById("locationBtn").addEventListener("click", () => {
    const status = document.getElementById("locationStatus");
    const button = document.getElementById("locationBtn");

    if (!navigator.geolocation) {
        status.textContent = "Geolocation is not supported by this browser.";
        return;
    }

    button.disabled = true;
    status.textContent = "Getting your location...";

    navigator.geolocation.getCurrentPosition(
        (position) => {
            signupLatitude = position.coords.latitude;
            signupLongitude = position.coords.longitude;

            status.textContent = "GPS location captured for delivery estimates. Please enter your complete delivery address before signing up.";
            button.disabled = false;
        },
        (error) => {
            signupLatitude = null;
            signupLongitude = null;

            status.textContent =
                "Could not get location. You can continue without it.";

            button.disabled = false;
        },
        {
            enableHighAccuracy: true,
            timeout: 15000,
            maximumAge: 0,
        }
    );
});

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

            const deliveryAddress = document.getElementById("address").value.trim();

            if (deliveryAddress.length < 5) {
                throw new Error("Please enter your complete delivery address. GPS location alone is not sufficient.");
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
                    address: deliveryAddress,
                    latitude: signupLatitude,
                    longitude: signupLongitude,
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

        profileLatitude = currentUser.latitude ?? null;
        profileLongitude = currentUser.longitude ?? null;

        document.getElementById("deliveryAddressInput").value = currentUser.address || "";

        document.getElementById("addressStatus").textContent = "";

        signupLatitude = null;
        signupLongitude = null;

        showApplication();

        await Promise.all([
            loadCart(),
            loadRestaurants(),
            loadOrderHistory()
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

    chatConfirmationId = null;

    signupLatitude = null;
    signupLongitude = null;

    profileLatitude = null;
    profileLongitude = null;

    document.getElementById("deliveryAddressInput").value = "";
    document.getElementById("addressStatus").textContent = "";

    document.getElementById("locationStatus").textContent =
        "Optional: Share your delivery location for better ETA estimates.";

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




let profileLatitude = null;
let profileLongitude = null;

// Capture the user's current delivery location.
document.getElementById("addressLocationBtn").addEventListener("click", () => {
    const button = document.getElementById("addressLocationBtn");
    const status = document.getElementById("addressStatus");

    if (!navigator.geolocation) {
        status.textContent = "Geolocation is not supported by this browser.";
        return;
    }

    button.disabled = true;
    status.textContent = "Getting your location...";

    navigator.geolocation.getCurrentPosition(
        (position) => {
            profileLatitude = position.coords.latitude;
            profileLongitude = position.coords.longitude;

            status.textContent = "GPS location captured for delivery estimates. Enter or verify your complete delivery address, then click Save Address.";

            button.disabled = false;
        },
        () => {
            status.textContent = "Could not get your location. Please try again.";
            button.disabled = false;
        },
        {
            enableHighAccuracy: true,
            timeout: 15000,
            maximumAge: 0,
        }
    );
});



// Save the delivery address and optional GPS coordinates.
document.getElementById("saveAddressBtn").addEventListener("click", async () => {
    const input = document.getElementById("deliveryAddressInput");
    const button = document.getElementById("saveAddressBtn");
    const status = document.getElementById("addressStatus");

    const address = input.value.trim();

    if (address.length < 5) {
        status.textContent = "Please enter a complete delivery address.";
        return;
    }

    button.disabled = true;
    status.textContent = "Saving delivery address...";

    try {
        const result = await apiRequest("/api/me/address", {
            method: "PUT",
            body: JSON.stringify({
                address,
                latitude: profileLatitude,
                longitude: profileLongitude,
            }),
        });

        status.textContent = result.message || "Delivery address saved successfully.";

    } catch (error) {
        status.textContent = `Could not save address: ${error.message}`;
    } finally {
        button.disabled = false;
    }
});




async function loadOrderHistory() {
    const container = document.getElementById("orderHistoryContent");

    try {
        const result = await apiRequest("/api/orders/history");

        if (!result.orders || result.orders.length === 0) {
            container.innerHTML = `
                <p class="order-history-empty">
                    No orders yet. Your completed orders will appear here.
                </p>
            `;
            return;
        }

        container.innerHTML = result.orders.map(order => `
            <div class="order-history-card">
                <div class="order-history-card-header">
                    <strong>Order #${order.order_id}</strong>
                    <span class="order-history-status">
                        ${escapeHTML(order.status)}
                    </span>
                </div>

                <div class="order-history-items">
                    ${order.items.map(item => `
                        <div>
                            ${escapeHTML(item.dish_name)}
                            × ${Number(item.quantity)}
                        </div>
                    `).join("")}
                </div>

                <div class="order-history-card-total">
                    <span>Total</span>
                    <strong>₹${Number(order.total).toFixed(2)}</strong>
                </div>

                <div class="order-history-actions">
                    <button
                        type="button"
                        class="track-order-btn"
                        data-order-id="${order.order_id}"
                    >
                        Track Order
                    </button>

                    ${["PLACED", "ACCEPTED"].includes(order.status) ? `
                        <button
                            type="button"
                            class="cancel-order-btn"
                            data-order-id="${order.order_id}"
                        >
                            Cancel Order
                        </button>
                    ` : ""}

                </div>
                <div
                    class="order-tracking-details"
                    id="orderTracking-${order.order_id}"
                >
                </div>
            </div>
        `).join("");

    } catch (error) {
        container.textContent = "Could not load order history.";
        console.error("Could not load order history:", error.message);
    }

    
}

document.getElementById("refreshOrderHistoryBtn").addEventListener("click", loadOrderHistory);

document.getElementById("toggleOrderHistoryBtn").addEventListener("click", () => {

    const panel = document.getElementById("orderHistoryPanel");

    const button = document.getElementById("toggleOrderHistoryBtn");

    const arrow = document.getElementById("orderHistoryArrow");

    const isExpanded = button.getAttribute("aria-expanded") === "true";

    panel.classList.toggle("hidden", isExpanded);

    button.setAttribute("aria-expanded", String(!isExpanded));
    
    arrow.textContent = isExpanded ? "▼" : "▲";
});



const orderTrackingTimers = new Map();

async function refreshOrderTracking(orderId) {

    const timerKey = Number(orderId);
    const trackingContainer = document.getElementById(
        `orderTracking-${orderId}`
    );

    if (!trackingContainer) return;

    try {
        const order = await apiRequest(`/api/orders/${orderId}`);

        const statuses = [
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "OUT_FOR_DELIVERY",
            "DELIVERED"
        ];

        if (order.status === "CANCELLED") {
            trackingContainer.innerHTML = `
                <p class="tracking-cancelled">
                    This order has been cancelled.
                </p>
            `;
            clearInterval(orderTrackingTimers.get(timerKey));
            orderTrackingTimers.delete(timerKey);
            return;
        }

        const currentIndex = statuses.indexOf(order.status);

        if (currentIndex === -1) {
            throw new Error("Unknown order status.");
        }

        trackingContainer.innerHTML = `
            <div class="order-progress">
                ${statuses.map((status, index) => `
                    <div class="order-progress-step ${
                        index < currentIndex ? "completed" :
                        index === currentIndex ? "current" : ""
                    }">
                        <span class="order-progress-dot"></span>
                        <span>${status.replaceAll("_", " ")}</span>
                    </div>
                `).join("")}
            </div>
        `;

        if (order.status === "DELIVERED") {
            clearInterval(orderTrackingTimers.get(orderId));
            orderTrackingTimers.delete(orderId);
        }

    } catch (error) {
        trackingContainer.textContent =
            `Could not track order: ${error.message}`;
    }
}

document.getElementById("orderHistoryContent").addEventListener("click", async (event) => {

    const cancelButton = event.target.closest(".cancel-order-btn");

    if (cancelButton) {
        const orderId = cancelButton.dataset.orderId;

        const confirmed = window.confirm(
            `Are you sure you want to cancel Order #${orderId}?`
        );

        if (!confirmed) return;

        cancelButton.disabled = true;
        cancelButton.textContent = "Cancelling...";

        try {
            await apiRequest(`/api/orders/${orderId}/cancel`, {
                method: "POST"
            });

            if (orderTrackingTimers.has(Number(orderId))) {
                clearInterval(orderTrackingTimers.get(Number(orderId)));
                orderTrackingTimers.delete(Number(orderId));
            }

            await loadOrderHistory();
            window.alert(`Order #${orderId} cancelled successfully.`);

        } catch (error) {
            window.alert(`Cancellation failed: ${error.message}`);
            cancelButton.disabled = false;
            cancelButton.textContent = "Cancel Order";
        }

        return;
    }

    const button = event.target.closest(".track-order-btn");

    if (!button) return;

    const orderId = button.dataset.orderId;

    button.disabled = true;
    button.textContent = "Loading...";

    try {
        // Stop any previous polling for this order.
        if (orderTrackingTimers.has(Number(orderId))) {
            clearInterval(orderTrackingTimers.get(Number(orderId)));
            orderTrackingTimers.delete(Number(orderId));
        }

        // Fetch the current status immediately.
        await refreshOrderTracking(orderId);

        // Refresh automatically every 4 seconds.
        const timer = setInterval(() => {
            refreshOrderTracking(orderId);
        }, 4000);

        orderTrackingTimers.set(Number(orderId), timer);

    } catch (error) {
        console.error("Tracking failed:", error);
    } finally {
        button.disabled = false;
        button.textContent = "Track Order";
    }
});



function syncMenuAddButtons(cart) {
    const cartDishIds = new Set(
        (cart.items || []).map(item => String(item.dish_id))
    );

    document.querySelectorAll(".add-to-cart-btn").forEach(button => {
        const isInCart = cartDishIds.has(button.dataset.dishId);

        button.textContent = isInCart ? "✓ Added" : "+ Add to cart";
        button.disabled = isInCart;
    });
}



function renderCart(cart) {
    const cartContent = document.getElementById("cartContent");
    const cartTotal = document.getElementById("cartTotal");

    const items = cart.items || [];

    const reviewOrderBtn = document.getElementById("reviewOrderBtn");
    reviewOrderBtn.disabled = items.length === 0;

    if (items.length === 0) {
        cartContent.innerHTML = `
            <div class="empty-cart">
                <span>🛒</span>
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
                        ₹${Number(item.unit_price).toFixed(2)} each
                    </small>

                    <div class="cart-quantity-controls">
                        <button
                            class="quantity-btn"
                            data-action="decrease"
                            data-dish-id="${escapeHTML(item.dish_id)}"
                            ${item.quantity <= 1 ? "disabled" : ""}
                        >−</button>

                        <span>${item.quantity}</span>

                        <button
                            class="quantity-btn"
                            data-action="increase"
                            data-dish-id="${escapeHTML(item.dish_id)}"
                            ${item.quantity >= 20 ? "disabled" : ""}
                        >+</button>

                        <button
                            class="remove-cart-btn"
                            data-action="remove"
                            data-dish-id="${escapeHTML(item.dish_id)}"
                        >Remove</button>
                    </div>
                </div>

                <strong>
                    ₹${Number(item.subtotal).toFixed(2)}
                </strong>
            </div>
        `).join("");
    }

    cartTotal.textContent =
        `₹${Number(cart.total || 0).toFixed(2)}`;

    syncMenuAddButtons(cart);

    // Keep an open order review panel synchronized with cart changes.
    if (
        currentOrderPreview &&
        !document.getElementById("orderReviewPanel").classList.contains("hidden")
    ) {
        refreshOrderPreview();
    }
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
        const maxDeliveryMinutes = document.getElementById("deliveryTimeFilter").value;
        const maxSpiceLevel = document.getElementById("spiceFilter").value;

        if (cuisine) params.set("cuisine", cuisine);
        if (maxPrice) params.set("max_price", maxPrice);
        if (minRating) params.set("min_rating", minRating);
        if (maxDeliveryMinutes) {
            params.set("max_delivery_minutes", maxDeliveryMinutes);
        }
        if (maxSpiceLevel !== "") {
            params.set("max_spice_level", maxSpiceLevel);
        }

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
                        <span>
                            🕒 ${restaurant.estimated_delivery_minutes != null
                                ? `${Number(restaurant.estimated_delivery_minutes)} min`
                                : "ETA unavailable"}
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
        if (button.textContent !== "✓ Added") {
            button.disabled = false;
        }
    }
});



// CART QUANTITY AND REMOVE CONTROLS

document.getElementById("cartContent").addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action]");

    if (!button) return;

    const action = button.dataset.action;
    const dishId = button.dataset.dishId;

    button.disabled = true;

    try {
        if (action === "remove") {
            const confirmed = window.confirm(
                "Remove this dish from your cart?"
            );

            if (!confirmed) {
                button.disabled = false;
                return;
            }

            const updatedCart = await apiRequest(
                `/api/cart/items/${encodeURIComponent(dishId)}`,
                { method: "DELETE" }
            );

            renderCart(updatedCart);
            return;
        }

        const quantityDisplay = button.parentElement.querySelector("span");
        const currentQuantity = Number(quantityDisplay.textContent);

        const newQuantity = action === "increase"
            ? currentQuantity + 1
            : currentQuantity - 1;

        const updatedCart = await apiRequest(
            `/api/cart/items/${encodeURIComponent(dishId)}`,
            {
                method: "PUT",
                body: JSON.stringify({
                    quantity: newQuantity
                })
            }
        );

        renderCart(updatedCart);

    } catch (error) {
        window.alert(`Cart update failed: ${error.message}`);
        await loadCart();
    }
});






let currentOrderPreview = null;

function renderOrderPreview(preview) {
    const panel = document.getElementById("orderReviewPanel");
    const itemsContainer = document.getElementById("orderReviewItems");

    itemsContainer.innerHTML = preview.items.map(item => `
        <div class="order-review-item">
            <span>
                ${escapeHTML(item.dish_name)} × ${item.quantity}
            </span>
            <strong>₹${Number(item.subtotal).toFixed(2)}</strong>
        </div>
    `).join("");

    document.getElementById("reviewTotal").textContent =
        `₹${Number(preview.total).toFixed(2)}`;

    document.getElementById("reviewBudget").textContent =
        `₹${Number(preview.budget).toFixed(2)}`;

    const budgetMessage = document.getElementById("reviewBudgetMessage");

    budgetMessage.textContent = preview.over_budget
        ? "⚠️ This order exceeds your preferred budget."
        : "✓ This order is within your preferred budget.";

    const extraSection = document.getElementById("extraConfirmationSection");
    const extraCheckbox = document.getElementById("confirmOver2000");

    extraSection.classList.toggle(
        "hidden",
        !preview.requires_extra_confirmation
    );

    extraCheckbox.checked = false;

    panel.classList.remove("hidden");
}


async function refreshOrderPreview() {
    try {
        const preview = await apiRequest("/api/orders/preview", {
            method: "POST"
        });

        currentOrderPreview = preview;
        renderOrderPreview(preview);
    } catch (error) {
        currentOrderPreview = null;
        document.getElementById("orderReviewPanel").classList.add("hidden");
        window.alert(`Could not refresh order preview: ${error.message}`);
    }
}


document.getElementById("reviewOrderBtn").addEventListener("click", async () => {
    const button = document.getElementById("reviewOrderBtn");

    button.disabled = true;
    button.textContent = "Preparing your order...";

    try {
        const preview = await apiRequest("/api/orders/preview", {
            method: "POST"
        });

        currentOrderPreview = preview;
        renderOrderPreview(preview);

    } catch (error) {
        currentOrderPreview = null;
        window.alert(`Could not prepare order: ${error.message}`);
    } finally {
        button.disabled = false;
        button.textContent = "Review Order →";
    }
});

document.getElementById("closeOrderReviewBtn").addEventListener("click", () => {
    document.getElementById("orderReviewPanel").classList.add("hidden");
});



document.getElementById("confirmOrderBtn").addEventListener("click", async () => {
    const button = document.getElementById("confirmOrderBtn");

    if (!currentOrderPreview) {
        window.alert("Please generate a fresh order preview first.");
        return;
    }

    const confirmOver2000 =
        document.getElementById("confirmOver2000").checked;

    if (
        currentOrderPreview.requires_extra_confirmation &&
        !confirmOver2000
    ) {
        window.alert(
            "Please confirm that you understand this order exceeds ₹2,000."
        );
        return;
    }

    const confirmed = window.confirm(
        `Place your order for ₹${Number(currentOrderPreview.total).toFixed(2)}?`
    );

    if (!confirmed) return;

    button.disabled = true;
    button.textContent = "Placing order...";

    try {
        const result = await apiRequest("/api/orders/place", {
            method: "POST",
            body: JSON.stringify({
                confirmation_id: currentOrderPreview.confirmation_id,
                confirm_over_2000: confirmOver2000
            })
        });

        currentOrderPreview = null;

        document.getElementById("orderReviewPanel").classList.add("hidden");

        await loadCart();
        await loadOrderHistory();

        window.alert(
            `🎉 Order placed successfully!\n\n` +
            `Order ID: ${result.order_id}\n` +
            `Total: ₹${Number(result.total).toFixed(2)}\n` +
            `Status: ${result.status}`
        );

    } catch (error) {
        window.alert(`Order placement failed: ${error.message}`);
    } finally {
        button.disabled = false;
        button.textContent = "Confirm & Place Order";
    }
});


// Twiggy Genie AI chat

const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const sendBtn = document.getElementById("sendBtn");
const conversationMessages = document.getElementById(
    "conversationMessages"
);

let conversationHistory = [];

function addChatMessage(message, sender) {
    const messageElement = document.createElement("div");

    messageElement.className =
        sender === "user" ? "user-message" : "assistant-message";

    if (sender === "user") {
        messageElement.textContent = message;
    } else {
        const html = marked.parse(message, {
            gfm: true,
            breaks: true
        });

        messageElement.innerHTML = DOMPurify.sanitize(html);
    }

    conversationMessages.appendChild(messageElement);

    messageElement.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
    });
}



function getToolLabel(tool) {
    const labels = {
        search_restaurants: "Searching restaurants",
        get_menu: "Retrieving restaurant menu",
        add_to_cart: "Adding dish to cart",
        view_cart: "Checking your cart",
        update_cart_item: "Updating cart",
        remove_cart_item: "Removing cart item",
        preview_order: "Preparing order preview",
        track_order: "Tracking your order",
        cancel_order: "Processing cancellation"
    };

    return labels[tool] || `Running ${tool}`;
}

function addToolActivity(tool) {
    const container = document.getElementById("toolActivity");

    container.classList.remove("hidden");

    const item = document.createElement("div");
    item.className = "tool-activity-item active";
    item.dataset.tool = tool;

    item.innerHTML = `
        <span class="tool-icon">⚙️</span>
        <span>${getToolLabel(tool)}...</span>
        <span class="tool-status">Working</span>
    `;

    container.appendChild(item);

    return item;
}

function completeToolActivity(item, success) {
    if (!item) return;

    item.classList.remove("active");
    item.classList.add("completed");

    const icon = item.querySelector(".tool-icon");
    const status = item.querySelector(".tool-status");

    icon.textContent = success ? "✓" : "⚠";
    status.textContent = success ? "Completed" : "Failed";
}

function clearToolActivity() {
    const container = document.getElementById("toolActivity");

    container.innerHTML = "";
    container.classList.add("hidden");
}




chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const message = messageInput.value.trim();

    if (!message || !authToken) return;

    clearToolActivity();
    addChatMessage(message, "user");

    messageInput.value = "";
    messageInput.disabled = true;
    sendBtn.disabled = true;
    sendBtn.textContent = "...";

    const loadingMessage = document.createElement("div");
    loadingMessage.className = "assistant-message";
    loadingMessage.textContent = "Twiggy Genie is thinking...";

    conversationMessages.appendChild(loadingMessage);

    let streamedText = "";
    let finalResult = null;
    let activeTool = null;

    try {
        const response = await fetch(`${API_BASE}/api/chat/stream`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "text/event-stream",
                "Authorization": `Bearer ${authToken}`
            },
            body: JSON.stringify({
                message,
                history: conversationHistory,
                confirmation_id: chatConfirmationId
            })
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));

            throw new Error(
                errorData.detail || "Streaming request failed."
            );
        }

        if (!response.body) {
            throw new Error("Streaming is unavailable.");
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        try {
            while (true) {
                const { done, value } = await reader.read();

                buffer += done
                    ? decoder.decode()
                    : decoder.decode(value, { stream: true });

                const events = buffer.split("\n\n");
                buffer = events.pop() || "";

                for (const rawEvent of events) {
                    const dataLine = rawEvent
                        .split("\n")
                        .find(line => line.startsWith("data: "));

                    if (!dataLine) continue;

                    const streamEvent = JSON.parse(dataLine.slice(6));

                    if (streamEvent.type === "tool_call") {
                        activeTool = addToolActivity(streamEvent.tool);
                    }

                    else if (streamEvent.type === "tool_result") {
                        completeToolActivity(
                            activeTool,
                            streamEvent.success
                        );

                        activeTool = null;
                    }

                    else if (streamEvent.type === "text_delta") {
                        streamedText += streamEvent.text;

                        loadingMessage.innerHTML = DOMPurify.sanitize(
                            marked.parse(streamedText, {
                                gfm: true,
                                breaks: true
                            })
                        );

                        conversationMessages.scrollTop =
                            conversationMessages.scrollHeight;
                    }

                    else if (streamEvent.type === "done") {
                        finalResult = streamEvent;
                    }

                    else if (streamEvent.type === "error") {
                        throw new Error(streamEvent.message);
                    }
                }

                if (done) break;
            }
        } finally {
            await reader.cancel().catch(() => {});
            reader.releaseLock();
        }

        if (!finalResult) {
            throw new Error("The response stream ended unexpectedly.");
        }

        const result = finalResult;

        if (result.order_preview?.confirmation_id) {
            chatConfirmationId = result.order_preview.confirmation_id;
        } else if (
            !result.awaiting_extra_confirmation &&
            !result.retain_confirmation
        ) {
            chatConfirmationId = null;
        }

        const html = marked.parse(result.response, {
            gfm: true,
            breaks: true
        });

        loadingMessage.innerHTML = DOMPurify.sanitize(html);

        currentOrderPreview = null;

        document.getElementById("orderReviewPanel")
            .classList.add("hidden");

        await loadCart();

        if (result.order_preview) {
            currentOrderPreview = result.order_preview;
            renderOrderPreview(result.order_preview);
        }

        if (result.order?.order_id) {
            await loadOrderHistory();
        }

        conversationHistory.push(
            { role: "user", content: message },
            { role: "assistant", content: result.response }
        );

        conversationHistory = conversationHistory.slice(-20);

    } catch (error) {
        completeToolActivity(activeTool, false);

        loadingMessage.textContent =
            `Sorry, I couldn't process that request: ${error.message}`;

        // A tool may have modified the cart before a stream failed.
        await loadCart().catch(() => {});

    } finally {
        messageInput.disabled = false;
        sendBtn.disabled = false;
        sendBtn.textContent = "➤";
        messageInput.focus();

        conversationMessages.scrollTop =
            conversationMessages.scrollHeight;
    }
});

