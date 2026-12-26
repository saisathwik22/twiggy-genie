from pydantic import BaseModel


class SearchDish(BaseModel):
    id: str
    name: str
    price: float
    veg_type: str
    spice_level: int
    rating: float
    prep_minutes: int
    estimated_delivery_minutes: int | None


class SearchRestaurant(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    distance_km: float | None
    estimated_delivery_minutes: int | None
    price_band: int
    matching_dish_count: int
    lowest_dish_price: float
    dishes: list[SearchDish]


class SearchRestaurantsResponse(BaseModel):
    restaurants: list[SearchRestaurant]


class MenuRestaurant(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    is_open: bool
    open_hours: str
    price_band: int


class MenuDish(BaseModel):
    id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: float
    prep_minutes: int
    rating: float


class MenuResponse(BaseModel):
    restaurant: MenuRestaurant
    count: int
    menu: list[MenuDish]


class CartItem(BaseModel):
    dish_id: str
    dish_name: str
    restaurant_id: str
    restaurant_name: str
    unit_price: float
    quantity: int
    subtotal: float


class CartResponse(BaseModel):
    cart_id: int | None
    version: int | None
    items: list[CartItem]
    item_count: int
    total: float


class OrderPreviewItem(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: float
    subtotal: float


class OrderPreviewResponse(BaseModel):
    status: str
    cart_id: int
    cart_version: int
    items: list[OrderPreviewItem]
    total: float
    budget: float
    over_budget: bool
    requires_extra_confirmation: bool
    confirmation_id: str
    expires_in_minutes: int
    message: str


class PlaceOrderResponse(BaseModel):
    status: str
    order_id: int
    total: float
    delivery_address: str
    message: str


class TrackOrderResponse(BaseModel):
    order_id: int
    status: str
    total: float
    delivery_address: str
    created_at: str
    items: list[OrderPreviewItem]


class CancelOrderResponse(BaseModel):
    order_id: int
    status: str
    message: str