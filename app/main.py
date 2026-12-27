from typing import Optional

from mcp.server.transport_security import TransportSecuritySettings

import json
import logging

from fastapi import FastAPI, Query, HTTPException, Depends
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.cart_service import (
    add_to_cart,
    view_cart,
    update_cart_item,
    remove_cart_item,
)

from app.order_service import preview_order, place_order

from app.database import get_connection, init_db
from app.seed import seed_database

from app.menu_service import get_menu

from fastapi import FastAPI, Query, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.restaurant_service import search_restaurants
from app.auth_service import (
    create_user,
    login_user,
    get_user_from_token,
)


from app.order_tracking_service import (
    track_order,
    cancel_order,
    # advance_order_status,
    get_order_history
)

from contextlib import asynccontextmanager

from app.mcp_server import mcp


from app.agent_service import run_agent, run_agent_stream


import asyncio

from app.order_simulator import run_order_simulator

from app.chat_confirmation_service import (
    handle_chat_confirmation,
    save_pending_confirmation,
)

logger = logging.getLogger(__name__)


# Create MCP application
mcp_app = mcp.streamable_http_app(
    streamable_http_path="/",
    stateless_http=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[
            "127.0.0.1",
            "127.0.0.1:*",
            "localhost",
            "localhost:*",
            "twiggy-genie-t035.onrender.com",
        ],
        allowed_origins=[
            "http://127.0.0.1:*",
            "http://localhost:*",
            "https://twiggy-genie-t035.onrender.com",
        ],
        validate_host=True,
        validate_origin=True,
    ),
)


# Manage MCP lifecycle through FastAPI
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()

    conn = get_connection()

    try:
        restaurant_count = conn.execute(
            "SELECT COUNT(*) FROM restaurants"
        ).fetchone()[0]

        dish_count = conn.execute(
            "SELECT COUNT(*) FROM dishes"
        ).fetchone()[0]
    finally:
        conn.close()

    if restaurant_count == 0 or dish_count == 0:
        seed_database()

    async with mcp_app.router.lifespan_context(mcp_app):
        simulator_task = asyncio.create_task(
            run_order_simulator()
        )

        try:
            yield

        finally:
            simulator_task.cancel()

            try:
                await simulator_task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering platform",
    version="1.0.0",
    lifespan=lifespan,
)

security = HTTPBearer(auto_error=False)


class SignupRequest(BaseModel):
    name: str
    email: str
    password: str = Field(min_length=8)
    city: str
    diet: str
    allergens: list[str] = Field(default_factory=list)
    budget: int = Field(default=500, ge=0)
    address: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)


class LoginRequest(BaseModel):
    email: str
    password: str

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(
        default_factory=list,
        max_length=20,
    )
    confirmation_id: Optional[str] = Field(
        default=None,
        max_length=128,
    )


class EvalTokenRequest(BaseModel):
    diet: str
    allergens: list[str] = []
    city: str
    budget: int = Field(default=500, ge=0)


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(ge=1, le=20)

class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str
    confirm_over_2000: bool = False


class AddressRequest(BaseModel):
    address: str = Field(min_length=5, max_length=500)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)

class OrderIdRequest(BaseModel):
    order_id: int = Field(gt=0)

def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Bearer token required",
        )

    user = get_user_from_token(credentials.credentials)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
        )

    return user


FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/api/signup")
def signup(data: SignupRequest):
    try:
        return create_user(
            name=data.name,
            email=data.email,
            password=data.password,
            city=data.city,
            diet=data.diet.lower(),
            allergens=data.allergens,
            budget=data.budget,
            address=data.address,
            latitude=data.latitude,
            longitude=data.longitude,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/login")
def login(data: LoginRequest):
    try:
        return login_user(
            email=data.email,
            password=data.password,
        )
    except ValueError as error:
        raise HTTPException(status_code=401, detail=str(error))



# Representative city-centre coordinates for simulated evaluation users.
EVAL_CITY_COORDINATES = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}


@app.post("/api/eval/token")
def create_eval_token(data: EvalTokenRequest):
    try:
        city = data.city.strip()

        latitude, longitude = EVAL_CITY_COORDINATES.get(
            city.lower(),
            (None, None),
        )

        result = create_user(
            name="Evaluation User",
            email=f"eval_{__import__('secrets').token_hex(12)}@twiggy.local",
            password=__import__('secrets').token_urlsafe(24),
            city=city,
            diet=data.diet.lower(),
            allergens=data.allergens,
            budget=data.budget,
            address=f"Simulated evaluation delivery address, {city}",
            latitude=latitude,
            longitude=longitude,
        )

        return {"token": result["token"]}

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))



@app.get("/api/me")
def my_profile(user=Depends(get_current_user)):
    return {"user": user}


@app.get("/api/restaurants")
def get_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    diet: str = "veg",
    allergens: Optional[str] = None,
    max_price: Optional[float] = Query(default=None, ge=0),
    min_rating: Optional[float] = Query(default=None, ge=0, le=5),
    max_delivery_minutes: Optional[int] = Query(default=None, ge=1),
    max_spice_level: Optional[int] = Query(default=None, ge=0, le=5),
    user=Depends(get_current_user),
):
    try:
        allergen_list = (
            [item.strip() for item in allergens.split(",") if item.strip()]
            if allergens else []
        )

        results = search_restaurants(
            city=city or user["city"],
            cuisine=cuisine,
            diet=user["diet"],
            allergens=user["allergens"],
            max_price=max_price,
            min_rating=min_rating,
            customer_latitude=user["latitude"],
            customer_longitude=user["longitude"],
            max_delivery_minutes=max_delivery_minutes,
            max_spice_level=max_spice_level,
        )

        return {
            "count": len(results),
            "restaurants": results,
        }

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str,
    diet: str = "veg",
    allergens: Optional[str] = None,
    user=Depends(get_current_user),
):
    try:
        allergen_list = {
            item.strip().casefold()
            for item in user["allergens"]
        }

        if allergens:
            allergen_list.update(
                item.strip().casefold()
                for item in allergens.split(",")
                if item.strip()
            )

        result = get_menu(
            restaurant_id=restaurant_id,
            diet=user["diet"],
            allergens=list(allergen_list),
        )

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Restaurant not found",
            )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )



@app.post("/api/cart/items")
def add_cart_item(
    data: AddToCartRequest,
    user=Depends(get_current_user),
):
    try:
        return add_to_cart(
            user_id=user["id"],
            dish_id=data.dish_id,
            quantity=data.quantity,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/api/cart")
def get_user_cart(user=Depends(get_current_user)):
    return view_cart(user["id"])


@app.put("/api/cart/items/{dish_id}")
def update_cart_item_endpoint(
    dish_id: str,
    data: UpdateCartItemRequest,
    user=Depends(get_current_user),
):
    try:
        return update_cart_item(
            user_id=user["id"],
            dish_id=dish_id,
            quantity=data.quantity,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.delete("/api/cart/items/{dish_id}")
def remove_cart_item_endpoint(
    dish_id: str,
    user=Depends(get_current_user),
):
    try:
        return remove_cart_item(
            user_id=user["id"],
            dish_id=dish_id,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))



@app.put("/api/me/address")
def update_delivery_address(
    data: AddressRequest,
    user=Depends(get_current_user),
):
    if (data.latitude is None) != (data.longitude is None):
        raise HTTPException(
            status_code=400,
            detail="Both latitude and longitude must be provided together.",
        )

    conn = get_connection()

    try:
        conn.execute(
            """
            UPDATE users
            SET address = ?,
                latitude = COALESCE(?, latitude),
                longitude = COALESCE(?, longitude)
            WHERE id = ?
            """,
            (
                data.address,
                data.latitude,
                data.longitude,
                user["id"],
            ),
        )

        conn.commit()

        return {
            "message": "Delivery address updated successfully",
            "address": data.address,
            "latitude": data.latitude,
            "longitude": data.longitude,
        }

    finally:
        conn.close()



@app.post("/api/orders/preview")
def order_preview(user=Depends(get_current_user)):
    try:
        return preview_order(user["id"])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/orders/place")
def order_placement(
    data: PlaceOrderRequest,
    user=Depends(get_current_user),
):
    try:
        return place_order(
            user_id=user["id"],
            confirmation_id=data.confirmation_id,
            confirm_over_2000=data.confirm_over_2000,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))



@app.get("/api/orders/history")
def get_order_history_endpoint(
    user=Depends(get_current_user),
):
    return get_order_history(user["id"])


@app.get("/api/orders/{order_id}")
def get_order_tracking(
    order_id: int,
    user=Depends(get_current_user),
):
    try:
        return track_order(user["id"], order_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.post("/api/orders/{order_id}/cancel")
def cancel_user_order(
    order_id: int,
    user=Depends(get_current_user),
):
    try:
        return cancel_order(user["id"], order_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


# @app.post("/api/orders/{order_id}/advance")
# def advance_user_order(
#     order_id: int,
#     user=Depends(get_current_user),
# ):
#     try:
#         return advance_order_status(user["id"], order_id)
#     except ValueError as error:
#         raise HTTPException(status_code=400, detail=str(error))



@app.post("/api/chat")
async def chat_with_genie(
    data: ChatRequest,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    user=Depends(get_current_user),
):
    try:
        # Validate conversation history.
        for item in data.history:
            if item.get("role") not in {"user", "assistant"}:
                raise ValueError("Invalid conversation history role.")

            content = item.get("content", "")

            if not content or len(content) > 4000:
                raise ValueError("Invalid conversation history content.")

        confirmation_result = handle_chat_confirmation(
            user_id=user["id"],
            message=data.message,
            reviewed_confirmation_id=data.confirmation_id,
        )

        if confirmation_result is not None:
            return {
                **confirmation_result,
                "user": {
                    "name": user["name"],
                    "city": user["city"],
                },
            }

        agent_result = await run_agent(
            message=data.message,
            access_token=credentials.credentials,
            history=data.history,
        )

        order_preview = agent_result.get("order_preview")

        if order_preview:
            save_pending_confirmation(
                user_id=user["id"],
                preview=order_preview,
            )

            lines = ["**Order preview**", ""]

            for item in order_preview["items"]:
                lines.append(
                    f"- {item['dish_name']} × {item['quantity']}"
                    f" — ₹{item['subtotal']:.2f}"
                )

            lines.append(
                f"\n**Total: ₹{order_preview['total']:.2f}**"
            )

            if order_preview["over_budget"]:
                lines.append(
                    "\n⚠️ This order exceeds your preferred budget."
                )

            if order_preview["requires_extra_confirmation"]:
                lines.append(
                    "\n⚠️ Orders above ₹2,000 require "
                    "additional confirmation."
                )

            lines.append(
                "\nType **Confirm order** to proceed."
            )

            lines.append(
                "This preview expires in 10 minutes."
            )

            agent_result["response"] = "\n".join(lines)

        return {
            "response": agent_result["response"],
            "order_preview": agent_result["order_preview"],
            "metrics": agent_result.get("metrics"),
            "user": {
                "name": user["name"],
                "city": user["city"],
            },
        }



    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Twiggy Genie could not process your request. Please try again.",
        )




@app.post("/api/chat/stream")
async def chat_with_genie_stream(
    data: ChatRequest,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    user=Depends(get_current_user),
):
    async def event_stream():

        try:
            # Validate conversation history.
            for item in data.history:
                if item.get("role") not in {"user", "assistant"}:
                    raise ValueError("Invalid conversation history role.")

                content = item.get("content", "")

                if not content or len(content) > 4000:
                    raise ValueError("Invalid conversation history content.")

            # Handle explicit order confirmation through the existing
            # secure backend confirmation service.
            confirmation_result = handle_chat_confirmation(
                user_id=user["id"],
                message=data.message,
                reviewed_confirmation_id=data.confirmation_id,
            )

            if confirmation_result is not None:
                yield (
                    "data: "
                    + json.dumps({
                        "type": "done",
                        **confirmation_result,
                        "user": {
                            "name": user["name"],
                            "city": user["city"],
                        },
                    }, ensure_ascii=False)
                    + "\n\n"
                )
                return

            # Run the streaming agent.
            async for agent_event in run_agent_stream(
                message=data.message,
                access_token=credentials.credentials,
                history=data.history,
            ):

                if agent_event["type"] in {
                    "tool_call",
                    "tool_result",
                    "text_delta",
                }:
                    yield (
                        "data: "
                        + json.dumps(agent_event, ensure_ascii=False)
                        + "\n\n"
                    )

                elif agent_event["type"] == "done":

                    order_preview = agent_event.get("order_preview")

                    if order_preview:
                        save_pending_confirmation(
                            user_id=user["id"],
                            preview=order_preview,
                        )

                        lines = ["**Order preview**", ""]

                        for item in order_preview["items"]:
                            lines.append(
                                f"- {item['dish_name']} × {item['quantity']}"
                                f" — ₹{item['subtotal']:.2f}"
                            )

                        lines.append(
                            f"\n**Total: ₹{order_preview['total']:.2f}**"
                        )

                        if order_preview["over_budget"]:
                            lines.append(
                                "\n⚠️ This order exceeds your preferred budget."
                            )

                        if order_preview["requires_extra_confirmation"]:
                            lines.append(
                                "\n⚠️ Orders above ₹2,000 require "
                                "additional confirmation."
                            )

                        lines.append(
                            "\nType **Yes** or **Confirm order** to proceed."
                        )
                        lines.append(
                            "This preview expires in 10 minutes."
                        )

                        final_response = "\n".join(lines)

                    else:
                        final_response = agent_event["response"]

                    yield (
                        "data: "
                        + json.dumps({
                            "type": "done",
                            "response": final_response,
                            "order_preview": order_preview,
                            "user": {
                                "name": user["name"],
                                "city": user["city"],
                            },
                        }, ensure_ascii=False)
                        + "\n\n"
                    )

        except ValueError as error:
            yield (
                "data: "
                + json.dumps({
                    "type": "error",
                    "message": str(error),
                }, ensure_ascii=False)
                + "\n\n"
            )

        except Exception:
            logger.exception("Genie streaming request failed")

            yield (
                "data: "
                + json.dumps({
                    "type": "error",
                    "message": (
                        "Twiggy Genie could not process your request. "
                        "Please try again."
                    ),
                }, ensure_ascii=False)
                + "\n\n"
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )




# Mount the MCP Streamable HTTP server

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static",
)

app.mount("/mcp", mcp_app)