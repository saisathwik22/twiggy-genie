import hashlib
import secrets
import sqlite3

import json

from app.database import get_connection


ALLOWED_DIETS = {"veg", "nonveg", "jain", "eggetarian"}


def hash_password(password):
    salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        310000,
    )

    return salt.hex() + ":" + password_hash.hex()


def verify_password(password, stored_hash):
    try:
        salt_hex, original_hash = stored_hash.split(":")
        salt = bytes.fromhex(salt_hex)

        new_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            310000,
        )

        return secrets.compare_digest(
            new_hash.hex(),
            original_hash,
        )

    except (ValueError, TypeError):
        return False


def hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def public_user(user):
    allergens = user["allergens"]

    if isinstance(allergens, str):
        allergens = json.loads(allergens)

    if not isinstance(allergens, list):
        raise ValueError("Invalid stored allergen profile")

    if not all(isinstance(item, str) for item in allergens):
        raise ValueError("Invalid stored allergen values")

    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "city": user["city"],
        "diet": user["diet"],
        "allergens": allergens,
        "budget": user["budget"],
        "address": user["address"],
        "latitude": user["latitude"],
        "longitude": user["longitude"],
    }



def create_user(
    name,
    email,
    password,
    city,
    diet,
    allergens,
    budget=500,
    address=None,
    latitude=None,
    longitude=None,
):
    email = email.strip().lower()
    name = name.strip()
    city = city.strip()

    if diet not in ALLOWED_DIETS:
        raise ValueError("Diet must be veg, nonveg, jain, or eggetarian")

    if not name or not email or not city:
        raise ValueError("Name, email, and city are required")

    if budget < 0:
        raise ValueError("Budget cannot be negative")

    if (latitude is None) != (longitude is None):
        raise ValueError("Both latitude and longitude must be provided together")

    if latitude is not None:
        if not (-90 <= latitude <= 90):
            raise ValueError("Invalid latitude")

        if not (-180 <= longitude <= 180):
            raise ValueError("Invalid longitude")

    password_hash = hash_password(password)
    token = secrets.token_urlsafe(32)
    token_hash = hash_token(token)

    conn = get_connection()

    try:
        cursor = conn.execute(
            """
            INSERT INTO users (
                name, email, password_hash, token_hash,
                city, diet, allergens, budget, address,
                latitude, longitude
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                email,
                password_hash,
                token_hash,
                city,
                diet,
                __import__("json").dumps(allergens),
                budget,
                address,
                latitude,
                longitude,
            ),
        )

        conn.commit()

        user = conn.execute(
            "SELECT * FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()

        return {
            "token": token,
            "user": public_user(user),
        }

    except sqlite3.IntegrityError:
        raise ValueError("An account with this email already exists")

    finally:
        conn.close()



def login_user(email, password):
    email = email.strip().lower()

    conn = get_connection()

    try:
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,),
        ).fetchone()

        if not user or not verify_password(
            password,
            user["password_hash"],
        ):
            raise ValueError("Invalid email or password")

        token = secrets.token_urlsafe(32)

        conn.execute(
            "UPDATE users SET token_hash = ? WHERE id = ?",
            (hash_token(token), user["id"]),
        )

        conn.commit()

        return {
            "token": token,
            "user": public_user(user),
        }

    finally:
        conn.close()


def get_user_from_token(token):
    if not token:
        return None

    token_hash = hash_token(token)

    conn = get_connection()

    try:
        user = conn.execute(
            "SELECT * FROM users WHERE token_hash = ?",
            (token_hash,),
        ).fetchone()

        if not user:
            return None

        return public_user(user)

    finally:
        conn.close()