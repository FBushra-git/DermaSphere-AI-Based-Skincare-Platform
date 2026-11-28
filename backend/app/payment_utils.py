from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Cart, CartItem, Inventory, Order, OrderItem


def release_order_inventory(db: Session, order: Order, *, restore_cart: bool) -> None:
    items = db.scalars(
        select(OrderItem).where(OrderItem.order_id == order.id)
    ).all()
    cart = None
    if restore_cart:
        cart = db.scalar(select(Cart).where(Cart.user_id == order.user_id))
        if cart is None:
            cart = Cart(user_id=order.user_id)
            db.add(cart)
            db.flush()

    for order_item in items:
        inventory = db.scalar(
            select(Inventory)
            .where(Inventory.product_id == order_item.product_id)
            .with_for_update()
        )
        if inventory is not None:
            inventory.available_quantity += order_item.quantity
            inventory.sold_quantity = max(
                0, inventory.sold_quantity - order_item.quantity
            )

        if cart is not None:
            cart_item = db.scalar(
                select(CartItem).where(
                    CartItem.cart_id == cart.id,
                    CartItem.product_id == order_item.product_id,
                )
            )
            if cart_item is None:
                db.add(
                    CartItem(
                        cart_id=cart.id,
                        product_id=order_item.product_id,
                        quantity=order_item.quantity,
                    )
                )
            else:
                cart_item.quantity += order_item.quantity
