"""FastAPI application."""

from contextlib import asynccontextmanager

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from shero_backend.api.routes.evaluations import router as evaluations_router
from shero_backend.api.routes.admin import router as admin_router
from shero_backend.api.routes.admin_tickets import router as admin_tickets_router
from shero_backend.api.routes.auth import router as auth_router
from shero_backend.api.routes.chat import router as chat_router
from shero_backend.api.routes.faq_index import router as faq_index_router
from shero_backend.api.routes.auth import AuthContext, current_user, get_db
from shero_backend.api.routes.tickets import customer_router, reviewer_router

from sqlalchemy.orm import Session

from shero_backend.repositories.database import init_db
from shero_backend.services.order_service import get_customer_order, list_customer_orders


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(evaluations_router)
app.include_router(admin_tickets_router)
app.include_router(chat_router)
app.include_router(faq_index_router)
app.include_router(customer_router)
app.include_router(reviewer_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/orders")
def list_orders(
    auth: Annotated[AuthContext, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict]:
    return jsonable_encoder(list_customer_orders(db, auth.user.id))


@app.get("/orders/{order_id}")
def read_order(
    order_id: str,
    auth: Annotated[AuthContext, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    order = get_customer_order(db, auth.user.id, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return jsonable_encoder(order)
