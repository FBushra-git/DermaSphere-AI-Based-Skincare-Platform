import os
from contextlib import asynccontextmanager
from decimal import Decimal

os.environ.setdefault("MYSQL_URL", "sqlite://")
os.environ.setdefault(
    "JWT_SECRET", "test-secret-key-that-is-long-enough-for-local-tests"
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import payments
from app.api.deps import get_db
from app.core.config import settings
from app.core.database import Base
from app.core.security import hash_password, verify_password
from app.main import app
from app.models import (
    Category,
    Ingredient,
    Inventory,
    Order,
    OrderItem,
    OrderPayment,
    OrderStatus,
    PaymentStatus,
    Product,
    ProductStatus,
    Role,
    SellerProfile,
    SkinConcern,
    SkinType,
    User,
)
from app.seed_catalog import (
    DEFAULT_CATEGORIES,
    DEFAULT_INGREDIENTS,
    DEFAULT_SKIN_CONCERNS,
    DEFAULT_SKIN_TYPES,
    SEED_PRODUCTS,
    VERIFIED_PRODUCT_IMAGES,
    seed_default_catalog,
)


@asynccontextmanager
async def empty_lifespan(_app):
    yield


@pytest.fixture
def client_and_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestSession = sessionmaker(bind=engine, expire_on_commit=False)
    Base.metadata.create_all(engine)
    app.router.lifespan_context = empty_lifespan

    def override_get_db():
        with TestSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestSession.begin() as session:
        session.add(
            User(
                name="Test Admin",
                email="admin@example.com",
                password_hash=hash_password("admin-test-password-123"),
                role=Role.ADMIN,
            )
        )
        skin_type = SkinType(name="Test Combination")
        concern = SkinConcern(name="Test Dryness")
        ingredient = Ingredient(
            name="Test Ceramide", benefits="Supports the skin barrier"
        )
        session.add_all([skin_type, concern, ingredient])
        session.flush()
        record_ids = (skin_type.id, concern.id, ingredient.id)

    with TestClient(app) as client:
        yield client, TestSession, record_ids

    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def bearer(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_health_checks_database(client_and_session):
    client, _, _ = client_and_session

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_health_reports_database_unavailable(client_and_session, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError

    import app.main as main

    class UnavailableEngine:
        def connect(self):
            raise SQLAlchemyError("database connection failed")

    monkeypatch.setattr(main, "engine", UnavailableEngine())
    client, _, _ = client_and_session

    response = client.get("/api/health")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database connection is unavailable"


def test_customer_seller_admin_flow(client_and_session):
    client, _, record_ids = client_and_session
    skin_type_id, concern_id, ingredient_id = record_ids

    admin_registration = client.post(
        "/api/auth/register",
        json={
            "name": "Admin",
            "email": "fake-admin@example.com",
            "password": "test-password-123",
            "role": "admin",
        },
    )
    assert admin_registration.status_code == 422

    seller_signup = client.post(
        "/api/auth/register",
        json={
            "name": "Seller",
            "email": "seller@example.com",
            "password": "seller-test-password-123",
            "role": "seller",
            "store_name": "Care Store",
        },
    )
    assert seller_signup.status_code == 201
    seller_headers = {"Authorization": f"Bearer {seller_signup.json()['access_token']}"}
    seller_profile = client.patch(
        "/api/seller/profile",
        headers=seller_headers,
        json={
            "store_name": "Care Store Updated",
            "description": "Gentle skin essentials.",
        },
    )
    assert seller_profile.status_code == 200
    assert seller_profile.json()["store_name"] == "Care Store Updated"

    product_response = client.post(
        "/api/products",
        headers=seller_headers,
        json={
            "name": "Barrier Cream",
            "brand": "Care Lab",
            "description": "A daily moisturizer made for a gentle skincare routine.",
            "price": "14.50",
            "stock_quantity": 3,
            "ingredient_ids": [ingredient_id],
            "skin_type_ids": [skin_type_id],
            "skin_concern_ids": [concern_id],
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["id"]
    assert client.get("/api/products").json()["total"] == 0

    admin_headers = bearer(client, "admin@example.com", "admin-test-password-123")
    category_create = client.post(
        "/api/admin/categories",
        headers=admin_headers,
        json={"name": "Test Category", "description": "A test group."},
    )
    assert category_create.status_code == 201
    category_id = category_create.json()["id"]
    category_update = client.patch(
        f"/api/admin/categories/{category_id}",
        headers=admin_headers,
        json={"name": "Hydration", "is_active": True},
    )
    assert category_update.status_code == 200
    assert category_update.json()["name"] == "Hydration"
    assert client.get("/api/admin/categories", headers=admin_headers).status_code == 200
    assert (
        client.delete(
            f"/api/admin/categories/{category_id}", headers=admin_headers
        ).status_code
        == 204
    )
    assert all(
        row["name"] != "Hydration" for row in client.get("/api/categories").json()
    )

    seller_records = client.get("/api/admin/sellers", headers=admin_headers)
    assert seller_records.status_code == 200
    seller_record = seller_records.json()[0]
    verification = client.patch(
        f"/api/admin/sellers/{seller_record['id']}/verification",
        headers=admin_headers,
        json={"verification_status": "verified"},
    )
    assert verification.status_code == 200
    assert verification.json()["verification_status"] == "verified"
    assert (
        client.patch(
            f"/api/admin/products/{product_id}/approve",
            headers=admin_headers,
            json={"comment": "Reviewed"},
        ).status_code
        == 200
    )
    detail = client.get(f"/api/products/{product_id}")
    assert detail.status_code == 200
    assert detail.json()["ingredients"][0]["name"] == "Test Ceramide"
    assert detail.json()["suitable_skin_types"] == ["Test Combination"]
    ingredient_detail = client.get(f"/api/ingredients/{ingredient_id}")
    assert ingredient_detail.status_code == 200
    assert ingredient_detail.json()["name"] == "Test Ceramide"
    assert ingredient_detail.json()["products"][0]["id"] == product_id
    assert (
        client.delete(
            f"/api/admin/skin-types/{skin_type_id}", headers=admin_headers
        ).status_code
        == 409
    )
    seller_edit = client.patch(
        f"/api/seller/products/{product_id}",
        headers=seller_headers,
        json={
            "name": "Barrier Cream Updated",
            "ingredient_ids": [ingredient_id],
            "skin_type_ids": [skin_type_id],
            "skin_concern_ids": [concern_id],
        },
    )
    assert seller_edit.status_code == 200
    assert seller_edit.json()["status"] == "pending"
    assert client.get("/api/products").json()["total"] == 0
    assert (
        client.patch(
            f"/api/admin/products/{product_id}/approve",
            headers=admin_headers,
            json={"comment": "Updated listing reviewed"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/admin/users/{seller_signup.json()['user']['id']}/role",
            headers=admin_headers,
            json={"role": "customer"},
        ).status_code
        == 409
    )
    seller_listing = client.get("/api/seller/products", headers=seller_headers)
    assert seller_listing.json()[0]["ingredient_ids"] == [ingredient_id]
    assert client.get("/api/ingredients/missing").status_code == 404

    customer_signup = client.post(
        "/api/auth/register",
        json={
            "name": "Customer",
            "email": "customer@example.com",
            "password": "customer-test-password-123",
        },
    )
    assert customer_signup.status_code == 201
    customer_headers = {
        "Authorization": f"Bearer {customer_signup.json()['access_token']}"
    }
    profile = client.put(
        "/api/users/profile/skin",
        headers=customer_headers,
        json={
            "skin_type_id": skin_type_id,
            "skin_concern_ids": [concern_id],
            "budget_min": "5",
            "budget_max": "30",
        },
    )
    assert profile.status_code == 200
    promoted = client.patch(
        f"/api/admin/users/{customer_signup.json()['user']['id']}/role",
        headers=admin_headers,
        json={"role": "seller", "store_name": "Customer Store"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "seller"
    assert (
        client.patch(
            f"/api/admin/users/{customer_signup.json()['user']['id']}/role",
            headers=admin_headers,
            json={"role": "customer"},
        ).status_code
        == 200
    )

    assert (
        client.post(f"/api/wishlist/{product_id}", headers=customer_headers).status_code
        == 201
    )
    assert len(client.get("/api/wishlist", headers=customer_headers).json()) == 1
    assert (
        client.post(
            "/api/cart/items",
            headers=customer_headers,
            json={"product_id": product_id, "quantity": 2},
        ).status_code
        == 201
    )
    assert client.get("/api/cart", headers=customer_headers).json()[
        "subtotal"
    ] == Decimal("29.00")
    assert (
        client.post(
            "/api/products/{product_id}/reviews".format(product_id=product_id),
            headers=customer_headers,
            json={"rating": 5},
        ).status_code
        == 403
    )

    order_response = client.post(
        "/api/orders",
        headers=customer_headers,
        json={"shipping_address": "12 Example Road, Dhaka"},
    )
    assert order_response.status_code == 201
    order_id = order_response.json()["id"]
    seller_orders = client.get("/api/seller/orders", headers=seller_headers)
    assert seller_orders.status_code == 200
    assert seller_orders.json()[0]["can_manage_order"] is True
    assert (
        client.patch(
            f"/api/seller/orders/{order_id}/status",
            headers=seller_headers,
            json={"status": "confirmed"},
        ).json()["status"]
        == "confirmed"
    )
    admin_order = client.patch(
        f"/api/admin/orders/{order_id}/status",
        headers=admin_headers,
        json={"status": "delivered"},
    )
    assert admin_order.status_code == 200
    assert admin_order.json()["status"] == "delivered"
    review = client.post(
        f"/api/products/{product_id}/reviews",
        headers=customer_headers,
        json={"rating": 5, "body": "A nice lightweight texture."},
    )
    assert review.status_code == 201

    routine = client.post(
        "/api/routines",
        headers=customer_headers,
        json={"name": "Morning routine", "routine_type": "morning"},
    )
    assert routine.status_code == 201
    routine_id = routine.json()["id"]
    assert (
        client.post(
            f"/api/routines/{routine_id}/products",
            headers=customer_headers,
            json={"product_id": product_id, "sequence": 1},
        ).status_code
        == 201
    )
    assert (
        client.patch(
            f"/api/routines/{routine_id}",
            headers=seller_headers,
            json={"name": "Not yours"},
        ).status_code
        == 404
    )

    seller_products = client.get("/api/seller/products", headers=seller_headers)
    assert seller_products.status_code == 200
    assert seller_products.json()[0]["available_quantity"] == 1
    assert (
        client.put(
            f"/api/seller/products/{product_id}/inventory",
            headers=seller_headers,
            json={"available_quantity": 8},
        ).status_code
        == 200
    )
    assert client.get("/api/seller/orders", headers=seller_headers).status_code == 200
    assistant_response = client.post(
        "/api/ai/chat",
        headers=customer_headers,
        json={"query": "ceramide moisturizer for dry skin", "limit": 3},
    )
    assert assistant_response.status_code == 200
    assert assistant_response.json()["recommendations"][0]["id"] == product_id
    assert "cannot diagnose" in assistant_response.json()["response"]
    assert len(client.get("/api/ai/history", headers=customer_headers).json()) == 1

    inferred_filters = client.post(
        "/api/ai/chat",
        headers=customer_headers,
        json={"query": "moisturizer for dry skin under $10"},
    )
    assert inferred_filters.status_code == 200
    assert inferred_filters.json()["recommendations"] == []

    content = client.post(
        "/api/admin/content",
        headers=admin_headers,
        json={
            "title": "Skin barrier basics",
            "category": "Guide",
            "is_published": True,
        },
    )
    assert content.status_code == 201
    assert client.get("/api/content").json()[0]["title"] == "Skin barrier basics"
    admin_content = client.get("/api/admin/content", headers=admin_headers)
    assert admin_content.status_code == 200
    content_id = content.json()["id"]
    assert (
        client.patch(
            f"/api/admin/content/{content_id}",
            headers=admin_headers,
            json={"is_published": False},
        ).status_code
        == 200
    )
    assert client.get("/api/content").json() == []
    assert (
        client.delete(
            f"/api/admin/content/{content_id}", headers=admin_headers
        ).status_code
        == 204
    )
    reports = client.get("/api/admin/reports/overview", headers=admin_headers)
    assert reports.status_code == 200
    assert reports.json()["total_users"] == 3


def test_account_admin_tools_and_order_cancellation(client_and_session):
    client, session_factory, _ = client_and_session
    admin_headers = bearer(client, "admin@example.com", "admin-test-password-123")

    seller_signup = client.post(
        "/api/auth/register",
        json={
            "name": "Seller",
            "email": "seller-admin@example.com",
            "password": "seller-test-password-123",
            "role": "seller",
            "store_name": "Admin Test Store",
        },
    )
    seller_headers = {"Authorization": f"Bearer {seller_signup.json()['access_token']}"}
    product = client.post(
        "/api/products",
        headers=seller_headers,
        json={
            "name": "Order Test Cream",
            "brand": "Test Lab",
            "description": "A simple moisturizer for daily order processing checks.",
            "price": "9.00",
            "stock_quantity": 3,
        },
    ).json()
    product_id = product["id"]
    assert (
        client.patch(
            f"/api/admin/products/{product_id}/approve",
            headers=admin_headers,
            json={},
        ).status_code
        == 200
    )

    customer = client.post(
        "/api/auth/register",
        json={
            "name": "Customer",
            "email": "customer-admin@example.com",
            "password": "customer-test-password-123",
        },
    ).json()
    customer_headers = {"Authorization": f"Bearer {customer['access_token']}"}
    profile = client.patch(
        "/api/users/profile",
        headers=customer_headers,
        json={"name": "Updated Customer", "phone": "+880 1700 000000"},
    )
    assert profile.status_code == 200
    assert profile.json()["name"] == "Updated Customer"

    assert (
        client.post(
            "/api/cart/items",
            headers=customer_headers,
            json={"product_id": product_id, "quantity": 1},
        ).status_code
        == 201
    )
    customer_order = client.post(
        "/api/orders",
        headers=customer_headers,
        json={"shipping_address": "9 Example Road, Dhaka"},
    ).json()
    assert (
        client.post(
            f"/api/orders/{customer_order['id']}/cancel",
            headers=customer_headers,
        ).status_code
        == 200
    )
    with session_factory() as session:
        inventory = session.get(Inventory, product_id)
        assert inventory.available_quantity == 3

    assert (
        client.post(
            "/api/cart/items",
            headers=customer_headers,
            json={"product_id": product_id, "quantity": 2},
        ).status_code
        == 201
    )
    admin_order = client.post(
        "/api/orders",
        headers=customer_headers,
        json={"shipping_address": "9 Example Road, Dhaka"},
    ).json()
    assert (
        client.patch(
            f"/api/admin/orders/{admin_order['id']}/status",
            headers=admin_headers,
            json={"status": "cancelled"},
        ).status_code
        == 200
    )
    with session_factory() as session:
        inventory = session.get(Inventory, product_id)
        assert inventory.available_quantity == 3

    assert client.get("/api/admin/users", headers=admin_headers).json()["total"] == 3
    assert len(client.get("/api/admin/sellers", headers=admin_headers).json()) == 1
    assert len(client.get("/api/admin/orders", headers=admin_headers).json()) == 2
    assert (
        client.patch(
            f"/api/admin/products/{product_id}/archive",
            headers=admin_headers,
            json={"comment": "No longer listed"},
        ).status_code
        == 200
    )
    assert client.get(f"/api/products/{product_id}").status_code == 404


def test_registration_stores_a_hashed_password_and_returns_token(client_and_session):
    client, session_factory, _ = client_and_session
    email = "registration-test@example.com"
    password = "registration-test-password-123"

    response = client.post(
        "/api/auth/register",
        json={"name": "Registration Test", "email": email, "password": password},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert "password_hash" not in body["user"]
    with session_factory() as session:
        user = session.get(User, body["user"]["id"])
        assert user is not None
        assert user.password_hash != password
        assert verify_password(password, user.password_hash)


def test_login_accepts_registered_credentials(client_and_session):
    client, _, _ = client_and_session
    email = "login-test@example.com"
    password = "login-test-password-123"
    registration = client.post(
        "/api/auth/register",
        json={"name": "Login Test", "email": email, "password": password},
    )
    assert registration.status_code == 201

    response = client.post(
        "/api/auth/login", json={"email": email, "password": password}
    )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == email
    assert response.json()["access_token"]


def test_admin_can_use_authenticated_ai_assistant(client_and_session):
    client, _, _ = client_and_session
    admin_headers = bearer(client, "admin@example.com", "admin-test-password-123")

    assert client.post("/api/ai/chat", json={"query": "Suggest a routine"}).status_code == 401
    assert client.get("/api/users/profile/skin", headers=admin_headers).status_code == 200

    chat = client.post(
        "/api/ai/chat",
        headers=admin_headers,
        json={"query": "Suggest a simple skincare routine"},
    )
    assert chat.status_code == 200

    history = client.get("/api/ai/history", headers=admin_headers)
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["query"] == "Suggest a simple skincare routine"


def test_ai_recommendations_cover_distinct_skin_profiles_and_budgets(
    client_and_session,
):
    client, session_factory, _ = client_and_session
    with session_factory.begin() as session:
        seed_default_catalog(session)

    registration = client.post(
        "/api/auth/register",
        json={
            "name": "AI Profile Test",
            "email": "ai-profile-test@example.com",
            "password": "ai-profile-test-password-123",
        },
    )
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    skin_types = {item["name"]: item["id"] for item in client.get("/api/skin-types").json()}
    concerns = {item["name"]: item["id"] for item in client.get("/api/skin-concerns").json()}

    dry_profile = client.put(
        "/api/users/profile/skin",
        headers=headers,
        json={
            "skin_type_id": skin_types["Dry"],
            "skin_concern_ids": [concerns["Dryness"]],
            "budget_min": "0",
            "budget_max": "1500",
        },
    )
    assert dry_profile.status_code == 200
    dry_chat = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"query": "moisturizer for dry skin", "limit": 4},
    )
    assert dry_chat.status_code == 200
    assert "Dry skin" in dry_chat.json()["response"]
    assert dry_chat.json()["recommendations"]
    assert all(
        Decimal(item["price"]) <= Decimal("1500")
        for item in dry_chat.json()["recommendations"]
    )

    oily_profile = client.put(
        "/api/users/profile/skin",
        headers=headers,
        json={
            "skin_type_id": skin_types["Oily"],
            "skin_concern_ids": [concerns["Acne and breakouts"]],
            "budget_min": "0",
            "budget_max": "1200",
        },
    )
    assert oily_profile.status_code == 200
    oily_chat = client.post(
        "/api/ai/chat",
        headers=headers,
        json={"query": "cleanser for acne and breakouts", "limit": 4},
    )
    assert oily_chat.status_code == 200
    assert "Oily skin" in oily_chat.json()["response"]
    assert oily_chat.json()["recommendations"]
    assert all(
        Decimal(item["price"]) <= Decimal("1200")
        for item in oily_chat.json()["recommendations"]
    )
    assert "Tea Tree Skin Clearing Facial Wash" in {
        item["name"] for item in oily_chat.json()["recommendations"]
    }


def test_login_rejects_invalid_credentials(client_and_session):
    client, _, _ = client_and_session
    email = "invalid-login-test@example.com"
    response = client.post(
        "/api/auth/register",
        json={
            "name": "Invalid Login Test",
            "email": email,
            "password": "valid-test-password-123",
        },
    )
    assert response.status_code == 201

    wrong_password = client.post(
        "/api/auth/login",
        json={"email": email, "password": "wrong-test-password-123"},
    )
    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "unknown-login-test@example.com", "password": "any-password"},
    )

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401


def test_protected_endpoints_require_and_accept_authentication(client_and_session):
    client, _, _ = client_and_session
    protected_paths = (
        "/api/auth/me",
        "/api/users/profile/skin",
        "/api/ai/history",
    )
    assert all(client.get(path).status_code == 401 for path in protected_paths)

    registration = client.post(
        "/api/auth/register",
        json={
            "name": "Protected Route Test",
            "email": "protected-route-test@example.com",
            "password": "protected-test-password-123",
        },
    )
    assert registration.status_code == 201
    token = registration.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    assert all(
        client.get(path, headers=headers).status_code == 200
        for path in protected_paths
    )


def test_default_skin_catalog_is_seeded_only_when_empty():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, expire_on_commit=False)

    try:
        with TestSession.begin() as session:
            seed_default_catalog(session)
        with TestSession.begin() as session:
            seed_default_catalog(session)
            assert set(session.scalars(select(Category.name))) == {
                name for name, _ in DEFAULT_CATEGORIES
            }
            assert set(session.scalars(select(Ingredient.name))) == {
                name for name, _ in DEFAULT_INGREDIENTS
            }
            assert set(session.scalars(select(SkinType.name))) == {
                name for name, _ in DEFAULT_SKIN_TYPES
            }
            assert set(session.scalars(select(SkinConcern.name))) == {
                name for name, _ in DEFAULT_SKIN_CONCERNS
            }
            seeded_products = session.scalars(
                select(Product).where(Product.name != "Existing Merchant Product")
            ).all()
            assert len(seeded_products) == len(SEED_PRODUCTS)
            assert all(
                product.image_url
                == VERIFIED_PRODUCT_IMAGES.get((product.brand, product.name))
                for product in seeded_products
            )
            assigned_images = [
                product.image_url
                for product in seeded_products
                if product.image_url is not None
            ]
            assert len(assigned_images) == len(set(assigned_images))
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_seed_catalog_populates_realistic_product_catalog():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    try:
        with TestSession.begin() as session:
            existing_user = User(
                name="Existing Merchant",
                email="existing-merchant@example.com",
                password_hash=hash_password("existing-merchant-password"),
                role=Role.SELLER,
            )
            session.add(existing_user)
            session.flush()
            existing_seller = SellerProfile(
                user_id=existing_user.id, store_name="Existing Merchant Store"
            )
            session.add(existing_seller)
            session.flush()
            session.add(
                Product(
                    seller_id=existing_seller.id,
                    name="Existing Merchant Product",
                    brand="Existing Brand",
                    description="An existing merchant listing that must be preserved.",
                    price=Decimal("19.99"),
                )
            )
            session.flush()
            seed_default_catalog(session)
            product_count = session.scalar(select(func.count(Product.id)))
            seller_count = session.scalar(select(func.count(SellerProfile.id)))
            assert product_count >= 25
            assert seller_count >= 2
            seeded_product = session.scalar(
                select(Product).where(Product.name == "Hydrating Facial Cleanser")
            )
            assert seeded_product is not None
            assert seeded_product.category_id is not None
            existing_product = session.scalar(
                select(Product).where(Product.name == "Existing Merchant Product")
            )
            assert existing_product is not None
            assert existing_product.price == Decimal("19.99")
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def _payment_test_customer_and_product(client, session_factory, *, stock=5):
    registration = client.post(
        "/api/auth/register",
        json={
            "name": "Payment Test Customer",
            "email": "payment-customer@example.com",
            "password": "payment-customer-password-123",
        },
    )
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}

    with session_factory.begin() as session:
        seller = User(
            name="Payment Test Seller",
            email="payment-seller@example.com",
            password_hash=hash_password("payment-seller-password-123"),
            role=Role.SELLER,
        )
        session.add(seller)
        session.flush()
        seller_profile = SellerProfile(
            user_id=seller.id, store_name="Payment Test Store"
        )
        session.add(seller_profile)
        session.flush()
        product = Product(
            seller_id=seller_profile.id,
            name="Payment Test Moisturizer",
            brand="Test Care",
            description="A test moisturizer for payment flow verification.",
            price=Decimal("25.50"),
            status=ProductStatus.APPROVED,
        )
        session.add(product)
        session.flush()
        product_id = product.id
        session.add(
            Inventory(
                product_id=product.id,
                available_quantity=stock,
                sold_quantity=0,
            )
        )

    return headers, product_id


def _start_payment_checkout(
    client, headers, product_id, *, quantity=2, request_id="123e4567-e89b-12d3-a456-426614174000"
):
    add_response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": quantity},
    )
    assert add_response.status_code == 201
    return client.post(
        "/api/payments/checkout",
        headers=headers,
        json={
            "shipping_address": "12 Example Road, Dhaka",
            "phone": "+8801712345678",
            "city": "Dhaka",
            "postal_code": "1207",
            "checkout_request_id": request_id,
            "total_amount": "0.01",
        },
    )


def _configure_payment_gateway(monkeypatch):
    monkeypatch.setattr(settings, "sslcommerz_store_id", "sandbox-store")
    monkeypatch.setattr(settings, "sslcommerz_store_password", "sandbox-password")


def test_payment_checkout_requires_auth_and_gateway_configuration(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    unauthorized = client.post(
        "/api/payments/checkout",
        json={"shipping_address": "12 Example Road, Dhaka"},
    )
    assert unauthorized.status_code == 401

    headers, product_id = _payment_test_customer_and_product(
        client, session_factory
    )
    add_response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": 1},
    )
    assert add_response.status_code == 201
    monkeypatch.setattr(settings, "sslcommerz_store_id", None)
    monkeypatch.setattr(settings, "sslcommerz_store_password", None)

    response = client.post(
        "/api/payments/checkout",
        headers=headers,
        json={
            "shipping_address": "12 Example Road, Dhaka",
            "phone": "+8801712345678",
            "city": "Dhaka",
            "postal_code": "1207",
            "checkout_request_id": "123e4567-e89b-12d3-a456-426614174000",
        },
    )

    assert response.status_code == 503
    assert client.get("/api/cart", headers=headers).json()["items"][0]["quantity"] == 1
    with session_factory() as session:
        assert session.scalar(select(func.count(Order.id))) == 0


def test_checkout_uses_database_total_and_is_idempotent(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(
        client, session_factory
    )
    _configure_payment_gateway(monkeypatch)
    sent_fields = {}

    def create_session(fields):
        sent_fields.update(fields)
        return {
            "status": "SUCCESS",
            "sessionkey": "session-test-123",
            "GatewayPageURL": (
                "https://sandbox.sslcommerz.com/gwprocess/v4/gw.php?Q=PAY"
            ),
        }

    monkeypatch.setattr(payments, "_create_gateway_session", create_session)

    response = _start_payment_checkout(client, headers, product_id)
    assert response.status_code == 200
    result = response.json()
    assert result["checkout_url"].startswith("https://sandbox.sslcommerz.com/")
    assert sent_fields["total_amount"] == "51.00"
    assert sent_fields["currency"] == "BDT"
    assert sent_fields["tran_id"]

    repeated = client.post(
        "/api/payments/checkout",
        headers=headers,
        json={
            "shipping_address": "12 Example Road, Dhaka",
            "phone": "+8801712345678",
            "city": "Dhaka",
            "postal_code": "1207",
            "checkout_request_id": "123e4567-e89b-12d3-a456-426614174000",
            "total_amount": "999999",
        },
    )
    assert repeated.status_code == 200
    assert repeated.json()["order_id"] == result["order_id"]
    assert repeated.json()["checkout_url"] == result["checkout_url"]

    with session_factory() as session:
        assert session.scalar(select(func.count(Order.id))) == 1
        assert session.scalar(select(func.count(OrderPayment.id))) == 1
        inventory = session.get(Inventory, product_id)
        assert inventory.available_quantity == 3
        assert inventory.sold_quantity == 2
    assert client.get("/api/cart", headers=headers).json()["items"] == []


@pytest.mark.parametrize(
    ("provider_status", "expected_status"),
    [
        ("FAILED", PaymentStatus.FAILED),
        ("CANCELLED", PaymentStatus.CANCELLED),
        ("EXPIRED", PaymentStatus.EXPIRED),
    ],
)
def test_failed_cancelled_and_expired_callbacks_restore_reserved_stock(
    client_and_session, monkeypatch, provider_status, expected_status
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(
        client, session_factory
    )
    _configure_payment_gateway(monkeypatch)
    monkeypatch.setattr(
        payments,
        "_create_gateway_session",
        lambda _: {
            "status": "SUCCESS",
            "sessionkey": "session-failed-test",
            "GatewayPageURL": (
                "https://sandbox.sslcommerz.com/gwprocess/v4/gw.php?Q=PAY"
            ),
        },
    )
    response = _start_payment_checkout(client, headers, product_id)
    assert response.status_code == 200
    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        transaction_id = payment.transaction_id
        amount = str(payment.amount)

    monkeypatch.setattr(
        payments,
        "_query_gateway_session",
        lambda _: {
            "APIConnect": "DONE",
            "sessionkey": "session-failed-test",
            "tran_id": transaction_id,
            "status": provider_status,
            "amount": amount,
            "currency_type": "BDT",
            "currency_amount": amount,
        },
    )
    callback = client.post(
        "/api/payments/sslcommerz/ipn",
        data={"tran_id": transaction_id, "status": provider_status},
    )
    assert callback.status_code == 200
    assert callback.json()["status"] == expected_status.value
    duplicate = client.post(
        "/api/payments/sslcommerz/ipn",
        data={"tran_id": transaction_id, "status": provider_status},
    )
    assert duplicate.status_code == 200

    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        order = session.scalar(select(Order))
        inventory = session.get(Inventory, product_id)
        assert payment.status == expected_status
        assert payment.active_user_id is None
        assert order.status == OrderStatus.CANCELLED
        assert inventory.available_quantity == 5
        assert inventory.sold_quantity == 0
    assert client.get("/api/cart", headers=headers).json()["items"][0]["quantity"] == 2


def test_successful_payment_is_validated_and_duplicate_ipn_is_idempotent(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(
        client, session_factory
    )
    _configure_payment_gateway(monkeypatch)
    monkeypatch.setattr(
        payments,
        "_create_gateway_session",
        lambda _: {
            "status": "SUCCESS",
            "sessionkey": "session-success-test",
            "GatewayPageURL": (
                "https://sandbox.sslcommerz.com/gwprocess/v4/gw.php?Q=PAY"
            ),
        },
    )
    response = _start_payment_checkout(client, headers, product_id)
    assert response.status_code == 200
    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        transaction_id = payment.transaction_id
        amount = str(payment.amount)
        order_id = payment.order_id

    transaction = {
        "APIConnect": "DONE",
        "sessionkey": "session-success-test",
        "tran_id": transaction_id,
        "status": "VALID",
        "val_id": "validation-success-123",
        "amount": amount,
        "currency_type": "BDT",
        "currency_amount": amount,
    }
    monkeypatch.setattr(payments, "_query_gateway_session", lambda _: transaction)
    monkeypatch.setattr(
        payments,
        "_validate_gateway_transaction",
        lambda _: {**transaction, "status": "VALIDATED"},
    )

    callback = client.post(
        "/api/payments/sslcommerz/ipn",
        data={"tran_id": transaction_id, "amount": "0.01", "currency": "USD"},
    )
    assert callback.status_code == 200
    assert callback.json()["status"] == PaymentStatus.PAID.value
    duplicate = client.post(
        "/api/payments/sslcommerz/ipn",
        data={"tran_id": transaction_id},
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["status"] == PaymentStatus.PAID.value

    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        order = session.get(Order, order_id)
        inventory = session.get(Inventory, product_id)
        assert payment.status == PaymentStatus.PAID
        assert payment.validation_id == "validation-success-123"
        assert order.status == OrderStatus.PENDING
        assert inventory.available_quantity == 3
        assert inventory.sold_quantity == 2
    order_response = client.get(
        f"/api/orders/{order_id}", headers=headers
    )
    assert order_response.status_code == 200
    assert order_response.json()["payment_status"] == PaymentStatus.PAID.value


def test_incorrect_provider_amount_never_marks_order_paid(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(
        client, session_factory
    )
    _configure_payment_gateway(monkeypatch)
    monkeypatch.setattr(
        payments,
        "_create_gateway_session",
        lambda _: {
            "status": "SUCCESS",
            "sessionkey": "session-wrong-amount",
            "GatewayPageURL": (
                "https://sandbox.sslcommerz.com/gwprocess/v4/gw.php?Q=PAY"
            ),
        },
    )
    response = _start_payment_checkout(client, headers, product_id)
    assert response.status_code == 200
    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        transaction_id = payment.transaction_id
        amount = payment.amount + Decimal("1.00")
    monkeypatch.setattr(
        payments,
        "_query_gateway_session",
        lambda _: {
            "APIConnect": "DONE",
            "sessionkey": "session-wrong-amount",
            "tran_id": transaction_id,
            "status": "VALID",
            "val_id": "validation-wrong-amount",
            "amount": str(amount),
            "currency_type": "BDT",
            "currency_amount": str(amount),
        },
    )

    callback = client.post(
        "/api/payments/sslcommerz/ipn", data={"tran_id": transaction_id}
    )

    assert callback.status_code == 502
    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        assert payment.status == PaymentStatus.INITIATED
        assert payment.validation_id is None


def test_stock_is_rechecked_before_payment_order_creation(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(
        client, session_factory, stock=3
    )
    _configure_payment_gateway(monkeypatch)
    monkeypatch.setattr(
        payments,
        "_create_gateway_session",
        lambda _: pytest.fail("Gateway must not be called when stock is insufficient"),
    )
    add_response = client.post(
        "/api/cart/items",
        headers=headers,
        json={"product_id": product_id, "quantity": 2},
    )
    assert add_response.status_code == 201
    with session_factory.begin() as session:
        inventory = session.get(Inventory, product_id)
        inventory.available_quantity = 1

    response = client.post(
        "/api/payments/checkout",
        headers=headers,
        json={
            "shipping_address": "12 Example Road, Dhaka",
            "phone": "+8801712345678",
            "city": "Dhaka",
            "postal_code": "1207",
            "checkout_request_id": "223e4567-e89b-12d3-a456-426614174000",
        },
    )

    assert response.status_code == 409
    assert "Insufficient stock" in response.json()["detail"]
    with session_factory() as session:
        assert session.scalar(select(func.count(Order.id))) == 0
        assert session.scalar(select(func.count(OrderPayment.id))) == 0
        assert session.get(Inventory, product_id).available_quantity == 1
    assert client.get("/api/cart", headers=headers).json()["items"][0]["quantity"] == 2


def test_unverified_success_callback_does_not_mark_order_paid(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(client, session_factory)
    _configure_payment_gateway(monkeypatch)
    monkeypatch.setattr(
        payments,
        "_create_gateway_session",
        lambda _: {
            "status": "SUCCESS",
            "sessionkey": "session-pending-test",
            "GatewayPageURL": (
                "https://sandbox.sslcommerz.com/gwprocess/v4/gw.php?Q=PAY"
            ),
        },
    )
    checkout = _start_payment_checkout(client, headers, product_id)
    assert checkout.status_code == 200
    with session_factory() as session:
        payment = session.scalar(select(OrderPayment))
        transaction_id = payment.transaction_id
        order_id = payment.order_id
        amount = str(payment.amount)

    monkeypatch.setattr(
        payments,
        "_query_gateway_session",
        lambda _: {
            "APIConnect": "DONE",
            "sessionkey": "session-pending-test",
            "tran_id": transaction_id,
            "status": "PENDING",
            "amount": amount,
            "currency_type": "BDT",
            "currency_amount": amount,
        },
    )
    callback = client.post(
        "/api/payments/sslcommerz/success",
        data={"tran_id": transaction_id, "status": "VALID"},
        follow_redirects=False,
    )

    assert callback.status_code == 303, callback.text
    assert callback.headers["location"].endswith(
        f"/customer/orders/{order_id}?payment=initiated"
    )
    with session_factory() as session:
        assert session.scalar(select(OrderPayment)).status == PaymentStatus.INITIATED
        assert session.scalar(select(Order)).status == OrderStatus.PENDING


def test_checkout_rejects_non_https_public_backend_url(
    client_and_session, monkeypatch
):
    client, session_factory, _ = client_and_session
    headers, product_id = _payment_test_customer_and_product(client, session_factory)
    _configure_payment_gateway(monkeypatch)
    monkeypatch.setattr(settings, "backend_url", "http://payments.example.net")

    response = _start_payment_checkout(client, headers, product_id)

    assert response.status_code == 503
    assert response.json()["detail"].startswith("BACKEND_URL")
    with session_factory() as session:
        assert session.scalar(select(func.count(Order.id))) == 0
        assert session.scalar(select(func.count(OrderPayment.id))) == 0
