
from mcp.server.mcpserver import MCPServer, Context

from app.auth_service import get_user_from_token

from app.cart_service import add_to_cart as add_to_cart_service
from app.cart_service import view_cart as view_cart_service
from app.cart_service import update_cart_item as update_cart_item_service
from app.cart_service import remove_cart_item as remove_cart_item_service

from app.order_service import preview_order as preview_order_service
from app.order_service import place_order as place_order_service

from app.order_tracking_service import track_order as track_order_service
from app.order_tracking_service import cancel_order as cancel_order_service

from app.mcp_schemas import (
    SearchRestaurantsResponse,
    MenuResponse,
    CartResponse,
    OrderPreviewResponse,
    PlaceOrderResponse,
    TrackOrderResponse,
    CancelOrderResponse,
)

# Create the MCP server
mcp = MCPServer(
    name="Twiggy Genie",
    title="Twiggy Genie Food Ordering",
    description="Order food from restaurants using AI assistants.",
    version="1.0.0",
)


# Authenticate each MCP request using its Bearer token
def get_authenticated_user(ctx: Context):
    headers = ctx.headers or {}

    authorization = headers.get("authorization", "")

    if not authorization.lower().startswith("bearer "):
        raise ValueError("Missing or invalid Bearer token")

    token = authorization.split(" ", 1)[1].strip()

    if not token:
        raise ValueError("Bearer token cannot be empty")

    user = get_user_from_token(token)

    if not user:
        raise ValueError("Invalid authentication token")

    return user



from app.restaurant_service import search_restaurants as search_restaurants_service
from app.menu_service import get_menu as get_menu_service



@mcp.tool(
    name="search_restaurants",
    description=(
        "Search restaurants using the authenticated user's dietary "
        "and allergen profile, with optional city, cuisine, price, "
        "rating, maximum delivery time and maximum spice level. "
        "Use restaurant_name to search for a named restaurant "
        "and dish_name to search for a named dish. "
        "Both name filters support case-insensitive partial matching. "
        "Do not use cuisine for restaurant or dish names. "
        "Delivery-time filtering requires the user's GPS location. "
        "Spice levels range from 0 (not spicy) to 5 (very spicy)."
    ),
    structured_output=True,
)
def search_restaurants_tool(
    ctx: Context,
    city: str = "",
    cuisine: str = "",
    max_price: float | None = None,
    min_rating: float | None = None,
    max_delivery_minutes: int | None = None,
    max_spice_level: int | None = None,
    restaurant_name: str = "",
    dish_name: str = "",
) -> SearchRestaurantsResponse:
    user = get_authenticated_user(ctx)

    if max_delivery_minutes is not None and max_delivery_minutes < 1:
        raise ValueError("Maximum delivery time must be positive.")

    if max_spice_level is not None:
        if not 0 <= max_spice_level <= 5:
            raise ValueError("Spice level must be between 0 and 5.")

    restaurants = search_restaurants_service(
        city=city or user["city"],
        cuisine=cuisine or None,
        diet=user["diet"],
        allergens=user["allergens"],
        max_price=max_price,
        min_rating=min_rating,
        customer_latitude=user["latitude"],
        customer_longitude=user["longitude"],
        max_delivery_minutes=max_delivery_minutes,
        max_spice_level=max_spice_level,
        restaurant_name=restaurant_name or None,
        dish_name=dish_name or None,
    )

    return SearchRestaurantsResponse(
        restaurants=restaurants,
    )




@mcp.tool(
    name="get_menu",
    description="Get a restaurant menu filtered using the authenticated user's dietary and allergen profile.",
    structured_output=True,
)
def get_menu_tool(
    ctx: Context,
    restaurant_id: str,
) -> MenuResponse:
    user = get_authenticated_user(ctx)

    result = get_menu_service(
        restaurant_id=restaurant_id,
        diet=user["diet"],
        allergens=user["allergens"],
    )

    if result is None:
        raise ValueError("Restaurant not found.")

    return MenuResponse.model_validate(result)



@mcp.tool(
    name="add_to_cart",
    description="Add a dish to the authenticated user's shopping cart.",
    structured_output=True,
)
def add_to_cart_tool(
    ctx: Context,
    dish_id: str,
    quantity: int = 1,
) -> CartResponse:
    user = get_authenticated_user(ctx)

    result = add_to_cart_service(
        user_id=user["id"],
        dish_id=dish_id,
        quantity=quantity,
    )

    return CartResponse.model_validate(result)

@mcp.tool(
    name="view_cart",
    description="View the authenticated user's current shopping cart.",
    structured_output=True,
)
def view_cart_tool(ctx: Context) -> CartResponse:
    user = get_authenticated_user(ctx)

    result = view_cart_service(user_id=user["id"])

    return CartResponse.model_validate(result)



@mcp.tool(
    name="update_cart_item",
    description=(
        "Set the quantity of an existing dish in the authenticated "
        "user's cart. Quantity must be between 1 and 20. "
        "Use view_cart to identify the correct dish ID."
    ),
    structured_output=True,
)
def update_cart_item_tool(
    ctx: Context,
    dish_id: str,
    quantity: int,
) -> CartResponse:
    user = get_authenticated_user(ctx)

    result = update_cart_item_service(
        user_id=user["id"],
        dish_id=dish_id,
        quantity=quantity,
    )

    return CartResponse.model_validate(result)


@mcp.tool(
    name="remove_cart_item",
    description=(
        "Remove a dish completely from the authenticated user's cart. "
        "Use view_cart to identify the correct dish ID."
    ),
    structured_output=True,
)
def remove_cart_item_tool(
    ctx: Context,
    dish_id: str,
) -> CartResponse:
    user = get_authenticated_user(ctx)

    result = remove_cart_item_service(
        user_id=user["id"],
        dish_id=dish_id,
    )

    return CartResponse.model_validate(result)




@mcp.tool(
    name="preview_order",
    description=(
        "Preview the authenticated user's cart before placing an order. "
        "Returns items, quantities, total, budget warnings and a "
        "single-use confirmation ID valid for 10 minutes. "
        "Show the preview to the user and obtain explicit confirmation "
        "before calling place_order. A preview does not place an order."
    ),
    structured_output=True,
)
def preview_order_tool(ctx: Context) -> OrderPreviewResponse:
    user = get_authenticated_user(ctx)

    result = preview_order_service(user_id=user["id"])

    return OrderPreviewResponse.model_validate(result)



@mcp.tool(
    name="place_order",
    description=(
        "Place an order only after the user has reviewed the order "
        "preview and explicitly confirmed placement. "
        "Requires a valid confirmation ID from preview_order. "
        "For orders above Rs. 2000, obtain additional explicit "
        "confirmation before setting confirm_over_2000 to true. "
        "Never call this tool automatically or without user consent."
    ),
    structured_output=True,
)
def place_order_tool(
    ctx: Context,
    confirmation_id: str,
    confirm_over_2000: bool = False,
) -> PlaceOrderResponse:
    user = get_authenticated_user(ctx)

    result = place_order_service(
        user_id=user["id"],
        confirmation_id=confirmation_id,
        confirm_over_2000=confirm_over_2000,
    )

    return PlaceOrderResponse.model_validate(result)



@mcp.tool(
    name="track_order",
    description="Track an order belonging to the authenticated user.",
    structured_output=True,
)
def track_order_tool(
    ctx: Context,
    order_id: int,
) -> TrackOrderResponse:
    user = get_authenticated_user(ctx)

    result = track_order_service(
        user_id=user["id"],
        order_id=order_id,
    )

    return TrackOrderResponse.model_validate(result)



@mcp.tool(
    name="cancel_order",
    description="Cancel an order belonging to the authenticated user, if its status permits cancellation.",
    structured_output=True,
)
def cancel_order_tool(
    ctx: Context,
    order_id: int,
) -> CancelOrderResponse:
    user = get_authenticated_user(ctx)

    result = cancel_order_service(
        user_id=user["id"],
        order_id=order_id,
    )

    return CancelOrderResponse.model_validate(result)
