"""Database access for customer-owned orders."""
from sqlalchemy import select
from shero_backend.models.order import Order


def get_customer_order(db, order_id, customer_id):
    return db.scalar(select(Order).where(Order.order_id == order_id, Order.customer_id == customer_id))


def list_customer_orders(db, customer_id):
    return list(db.scalars(select(Order).where(Order.customer_id == customer_id).order_by(Order.order_date.desc())))
