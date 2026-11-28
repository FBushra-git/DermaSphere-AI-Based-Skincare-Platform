import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi import Request as FastAPIRequest
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.shop import create_order_from_cart, customer_only
from app.core.config import settings
from app.core.database import get_db
from app.models import (
    Order,
    OrderPayment,
    OrderStatus,
    PaymentStatus,
    User,
)
from app.payment_utils import release_order_inventory
from app.schemas import SSLCOMMERZCheckoutInput

router = APIRouter(prefix="/api/payments", tags=["payments"])

SANDBOX_BASE_URL = "https://sandbox.sslcommerz.com"
LIVE_BASE_URL = "https://securepay.sslcommerz.com"
MINIMUM_BDT_AMOUNT = Decimal("10.00")
MAXIMUM_BDT_AMOUNT = Decimal("500000.00")
CALLBACK_BODY_LIMIT = 16384


class PaymentGatewayError(Exception):
    pass


def _gateway_base_url() -> str:
    return SANDBOX_BASE_URL if settings.sslcommerz_is_sandbox else LIVE_BASE_URL


def _configured_base_url(value: str, setting_name: str) -> str:
    try:
        parsed = urlparse(value)
        hostname = parsed.hostname
    except ValueError:
        hostname = None
        parsed = urlparse("")
    is_local = hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or not (
            parsed.scheme == "https"
            or (parsed.scheme == "http" and is_local)
        )
    ):
        raise HTTPException(
            status_code=503,
            detail=f"{setting_name} must be HTTPS, except for local development URLs.",
        )
    return value.rstrip("/")


def _require_gateway_configuration() -> tuple[str, str]:
    if not settings.sslcommerz_store_id or not settings.sslcommerz_store_password:
        raise HTTPException(
            status_code=503,
            detail=(
                "SSLCOMMERZ payment is not configured. Add merchant credentials "
                "to the backend environment."
            ),
        )
    return settings.sslcommerz_store_id, settings.sslcommerz_store_password


def _request_gateway_json(
    url: str, *, data: dict[str, str] | None = None
) -> dict:
    encoded = urlencode(data).encode("utf-8") if data is not None else None
    request = Request(
        url,
        data=encoded,
        headers={"Accept": "application/json"},
        method="POST" if encoded is not None else "GET",
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read(1024 * 1024))
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError):
        raise PaymentGatewayError("Could not communicate with SSLCOMMERZ") from None
    if not isinstance(payload, dict):
        raise PaymentGatewayError("SSLCOMMERZ returned an invalid response")
    return payload


def _create_gateway_session(fields: dict[str, str]) -> dict:
    store_id, store_password = _require_gateway_configuration()
    return _request_gateway_json(
        f"{_gateway_base_url()}/gwprocess/v4/api.php",
        data={
            **fields,
            "store_id": store_id,
            "store_passwd": store_password,
        },
    )


def _query_gateway_session(session_key: str) -> dict:
    store_id, store_password = _require_gateway_configuration()
    return _request_gateway_json(
        f"{_gateway_base_url()}/validator/api/merchantTransIDvalidationAPI.php?"
        + urlencode(
            {
                "sessionkey": session_key,
                "store_id": store_id,
                "store_passwd": store_password,
                "format": "json",
            }
        )
    )


def _validate_gateway_transaction(validation_id: str) -> dict:
    store_id, store_password = _require_gateway_configuration()
    return _request_gateway_json(
        f"{_gateway_base_url()}/validator/api/validationserverAPI.php?"
        + urlencode(
            {
                "val_id": validation_id,
                "store_id": store_id,
                "store_passwd": store_password,
                "format": "json",
            }
        )
    )


def _validate_hosted_url(value: object) -> str:
    if not isinstance(value, str):
        raise PaymentGatewayError("SSLCOMMERZ did not return a checkout URL")
    parsed = urlparse(value)
    allowed_host = urlparse(_gateway_base_url()).hostname
    if (
        parsed.scheme != "https"
        or parsed.hostname != allowed_host
        or not parsed.path.startswith("/gwprocess/v4/")
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise PaymentGatewayError("SSLCOMMERZ returned an unsafe checkout URL")
    return value


def _format_amount(value: Decimal) -> str:
    return format(value.quantize(Decimal("0.01")), "f")


def _payment_result(payment: OrderPayment) -> dict[str, str]:
    return {
        "order_id": payment.order_id,
        "checkout_url": payment.gateway_page_url or "",
        "payment_status": payment.status.value,
    }


def _active_payment(db: Session, user_id: str) -> OrderPayment | None:
    return db.scalar(
        select(OrderPayment)
        .where(OrderPayment.active_user_id == user_id)
        .with_for_update()
    )


def _payment_by_request_id(
    db: Session, request_id: str
) -> OrderPayment | None:
    return db.scalar(
        select(OrderPayment)
        .where(OrderPayment.checkout_request_id == request_id)
        .with_for_update()
    )


def _cancel_payment(
    db: Session, payment_id: str, new_status: PaymentStatus
) -> OrderPayment:
    payment = db.scalar(
        select(OrderPayment)
        .where(OrderPayment.id == payment_id)
        .with_for_update()
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.status == PaymentStatus.INITIATED:
        order = db.scalar(
            select(Order).where(Order.id == payment.order_id).with_for_update()
        )
        if order is not None and order.status != OrderStatus.CANCELLED:
            release_order_inventory(db, order, restore_cart=True)
            order.status = OrderStatus.CANCELLED
        payment.status = new_status
        payment.active_user_id = None
        db.commit()
    return payment


def _matches_amount_currency(data: dict, payment: OrderPayment) -> bool:
    currency = str(data.get("currency_type") or data.get("currency") or "").upper()
    amount = data.get("currency_amount")
    if amount is None:
        amount = data.get("amount")
    try:
        received_amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return False
    return currency == payment.currency and received_amount == payment.amount


def _verified_status(status: object) -> PaymentStatus | None:
    return {
        "FAILED": PaymentStatus.FAILED,
        "CANCELLED": PaymentStatus.CANCELLED,
        "EXPIRED": PaymentStatus.EXPIRED,
        "UNATTEMPTED": PaymentStatus.CANCELLED,
    }.get(str(status or "").upper())


def _apply_verified_transaction(
    db: Session, payment: OrderPayment, transaction: dict
) -> OrderPayment:
    if transaction.get("APIConnect") != "DONE":
        raise PaymentGatewayError("SSLCOMMERZ could not verify the transaction")
    if (
        transaction.get("tran_id") != payment.transaction_id
        or transaction.get("sessionkey") != payment.session_key
        or not _matches_amount_currency(transaction, payment)
    ):
        raise PaymentGatewayError("The verified transaction did not match the order")

    status = str(transaction.get("status", "")).upper()
    if status in {"VALID", "VALIDATED"}:
        validation_id = transaction.get("val_id")
        if not isinstance(validation_id, str) or not validation_id:
            raise PaymentGatewayError("SSLCOMMERZ did not return a validation ID")
        validated = _validate_gateway_transaction(validation_id)
        if (
            validated.get("status") not in {"VALID", "VALIDATED"}
            or validated.get("tran_id") != payment.transaction_id
            or validated.get("val_id") != validation_id
            or not _matches_amount_currency(validated, payment)
        ):
            raise PaymentGatewayError("SSLCOMMERZ rejected payment validation")

        locked_payment = db.scalar(
            select(OrderPayment)
            .where(OrderPayment.id == payment.id)
            .with_for_update()
        )
        if locked_payment is None:
            raise HTTPException(status_code=404, detail="Payment not found")
        if locked_payment.status == PaymentStatus.PAID:
            return locked_payment
        if locked_payment.status != PaymentStatus.INITIATED:
            locked_payment.status = PaymentStatus.REVIEW_REQUIRED
            locked_payment.validation_id = validation_id
            locked_payment.active_user_id = None
        else:
            locked_payment.status = PaymentStatus.PAID
            locked_payment.validation_id = validation_id
            locked_payment.active_user_id = None
            locked_payment.paid_at = datetime.now(timezone.utc)
        db.commit()
        return locked_payment

    terminal_status = _verified_status(status)
    if terminal_status is not None:
        return _cancel_payment(db, payment.id, terminal_status)
    if status == "PENDING":
        return payment
    raise PaymentGatewayError("SSLCOMMERZ returned an unknown transaction status")


def _reconcile_payment(db: Session, payment: OrderPayment) -> OrderPayment:
    if payment.session_key is None:
        raise PaymentGatewayError("SSLCOMMERZ session is not ready")
    transaction = _query_gateway_session(payment.session_key)
    return _apply_verified_transaction(db, payment, transaction)


def _callback_fields(body: bytes) -> dict[str, str]:
    if len(body) > CALLBACK_BODY_LIMIT:
        raise HTTPException(status_code=413, detail="Payment callback is too large")
    try:
        parsed = parse_qs(
            body.decode("utf-8"),
            keep_blank_values=True,
            strict_parsing=True,
            max_num_fields=50,
        )
    except (UnicodeDecodeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Invalid payment callback") from exc
    transaction_ids = parsed.get("tran_id", [])
    if len(transaction_ids) != 1 or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,30}", transaction_ids[0]
    ):
        raise HTTPException(status_code=400, detail="Invalid payment callback")
    return {"tran_id": transaction_ids[0]}


def _redirect_to_order(payment: OrderPayment, state: str) -> RedirectResponse:
    frontend_url = _configured_base_url(settings.frontend_url, "FRONTEND_URL")
    return RedirectResponse(
        url=f"{frontend_url}/customer/orders/{payment.order_id}?payment={state}",
        status_code=303,
    )


@router.post("/checkout")
def create_checkout(
    payload: SSLCOMMERZCheckoutInput,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    customer_only(user)
    _require_gateway_configuration()
    _configured_base_url(settings.frontend_url, "FRONTEND_URL")
    api_base = _configured_base_url(settings.backend_url, "BACKEND_URL")

    request_id = str(payload.checkout_request_id)
    existing = _payment_by_request_id(db, request_id)
    if existing is not None:
        if existing.user_id != user.id:
            raise HTTPException(status_code=409, detail="Checkout request already used")
        if existing.status == PaymentStatus.INITIATED and existing.gateway_page_url:
            return _payment_result(existing)
        raise HTTPException(
            status_code=409,
            detail=(
                "This checkout attempt is no longer available. "
                "Start a new checkout."
            ),
        )

    active = _active_payment(db, user.id)
    if active is not None:
        if active.status == PaymentStatus.INITIATED and active.gateway_page_url:
            return _payment_result(active)
        raise HTTPException(
            status_code=409, detail="An existing checkout attempt is still processing"
        )

    try:
        order = create_order_from_cart(
            db, user, payload.shipping_address, commit=False
        )
        if not MINIMUM_BDT_AMOUNT <= order.total_amount <= MAXIMUM_BDT_AMOUNT:
            db.rollback()
            raise HTTPException(
                status_code=422,
                detail=(
                    "SSLCOMMERZ accepts order totals from BDT 10.00 "
                    "to BDT 500000.00"
                ),
            )
        payment = OrderPayment(
            order_id=order.id,
            user_id=user.id,
            active_user_id=user.id,
            checkout_request_id=request_id,
            transaction_id=f"DS{uuid4().hex[:28]}",
            amount=order.total_amount,
            currency="BDT",
            status=PaymentStatus.INITIATED,
        )
        db.add(payment)
        db.commit()
        db.refresh(payment)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Another checkout attempt is already in progress"
        ) from exc

    callbacks = f"{api_base}/api/payments/sslcommerz"
    address = payload.shipping_address.strip()
    city = payload.city.strip()
    fields = {
        "total_amount": _format_amount(payment.amount),
        "currency": "BDT",
        "tran_id": payment.transaction_id,
        "success_url": f"{callbacks}/success",
        "fail_url": f"{callbacks}/failed",
        "cancel_url": f"{callbacks}/cancelled",
        "ipn_url": f"{callbacks}/ipn",
        "cus_name": user.name[:50],
        "cus_email": user.email[:50],
        "cus_add1": address[:50],
        "cus_city": city,
        "cus_postcode": payload.postal_code.strip(),
        "cus_country": "Bangladesh",
        "cus_phone": payload.phone.strip(),
        "shipping_method": "YES",
        "ship_name": user.name[:50],
        "ship_add1": address[:50],
        "ship_city": city,
        "ship_postcode": payload.postal_code.strip(),
        "ship_country": "Bangladesh",
        "product_name": "DermaSphere skincare order",
        "product_category": "healthcare",
        "product_profile": "physical-goods",
    }
    try:
        response = _create_gateway_session(fields)
        if response.get("status") != "SUCCESS":
            raise PaymentGatewayError("SSLCOMMERZ could not initialize checkout")
        gateway_url = _validate_hosted_url(response.get("GatewayPageURL"))
        session_key = response.get("sessionkey")
        if not isinstance(session_key, str) or not session_key:
            raise PaymentGatewayError("SSLCOMMERZ returned an invalid session")
    except PaymentGatewayError as exc:
        _cancel_payment(db, payment.id, PaymentStatus.FAILED)
        raise HTTPException(
            status_code=502, detail="Could not start payment with SSLCOMMERZ"
        ) from exc

    payment = db.scalar(
        select(OrderPayment)
        .where(OrderPayment.id == payment.id)
        .with_for_update()
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    payment.gateway_page_url = gateway_url
    payment.session_key = session_key
    db.commit()
    return _payment_result(payment)


def _handle_callback(body: bytes, db: Session) -> OrderPayment:
    fields = _callback_fields(body)
    payment = db.scalar(
        select(OrderPayment).where(
            OrderPayment.transaction_id == fields["tran_id"]
        )
    )
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment transaction not found")
    try:
        return _reconcile_payment(db, payment)
    except PaymentGatewayError as exc:
        raise HTTPException(
            status_code=502, detail="Could not verify the SSLCOMMERZ payment status"
        ) from exc


@router.post("/sslcommerz/ipn")
async def sslcommerz_ipn(
    request: FastAPIRequest, db: Session = Depends(get_db)
):
    payment = _handle_callback(await request.body(), db)
    return {"status": payment.status.value}


@router.post("/sslcommerz/success")
async def sslcommerz_success(
    request: FastAPIRequest, db: Session = Depends(get_db)
):
    payment = _handle_callback(await request.body(), db)
    return _redirect_to_order(payment, payment.status.value)


@router.post("/sslcommerz/failed")
async def sslcommerz_failed(
    request: FastAPIRequest, db: Session = Depends(get_db)
):
    payment = _handle_callback(await request.body(), db)
    return _redirect_to_order(payment, payment.status.value)


@router.post("/sslcommerz/cancelled")
async def sslcommerz_cancelled(
    request: FastAPIRequest, db: Session = Depends(get_db)
):
    payment = _handle_callback(await request.body(), db)
    return _redirect_to_order(payment, payment.status.value)
