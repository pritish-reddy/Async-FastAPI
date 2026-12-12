from decimal import Decimal

from sqlalchemy import Select, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import raiseload, selectinload

from api_course.inventory import services
from api_course.orders.cursor import OrderHistoryCursor
from api_course.orders.exceptions import (
    BuyerNotFoundError,
    OrderNotFoundError,
    OrderTotalTooLargeError,
)
from api_course.orders.models import MAX_ORDER_TOTAL, Order, OrderItem, OrderStatus
from api_course.orders.schemas import (
    OrderCreate,
    OrderDetailResponse,
    OrderHistoryPage,
    OrderResponse,
)
from api_course.products.exceptions import ProductNotFoundError
from api_course.products.models import Product
from api_course.users.models import User


async def create_order(
    payload: OrderCreate, user_id: int, session: AsyncSession
) -> OrderResponse:
    items = sorted(payload.items, key=lambda item: item.product_id)
    product_ids = [item.product_id for item in items]

    async with session.begin():
        # Keep the buyer's key present until the order's foreign key is written.
        buyer_stmt = (
            select(User.id)
            .where(User.id == user_id, User.is_active.is_(True))
            .with_for_update(read=True, key_share=True)
        )
        buyer_id = await session.scalar(buyer_stmt)
        if buyer_id is None:
            raise BuyerNotFoundError(user_id)

        product_stmt = (
            select(Product)
            .where(Product.id.in_(product_ids), Product.is_active.is_(True))
            .order_by(Product.id.asc())
            .with_for_update()
        )
        products = {
            product.id: product
            for product in (await session.scalars(product_stmt)).all()
        }

        for product_id in product_ids:
            if product_id not in products:
                raise ProductNotFoundError(product_id)

        total_amount = sum(
            (products[item.product_id].price * item.quantity for item in items),
            start=Decimal("0.00"),
        )
        if total_amount > MAX_ORDER_TOTAL:
            raise OrderTotalTooLargeError(MAX_ORDER_TOTAL)

        for item in items:
            await services.deduct_stock(
                session=session,
                product_id=item.product_id,
                quantity=item.quantity,
            )

        order = Order(
            user_id=buyer_id,
            status=OrderStatus.PENDING,
            total_amount=total_amount,
        )

        session.add(order)
        await session.flush()

        for item in items:
            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=item.product_id,
                    quantity=item.quantity,
                    unit_price=products[item.product_id].price,
                )
            )

        await session.refresh(order)
        return OrderResponse.model_validate(order)


def _select_customer_orders(customer_id: int) -> Select[Order]:
    return (
        select(Order)
        .where(Order.user_id == customer_id)
        .options(
            raiseload("*"),
            selectinload(Order.items)
            .joinedload(OrderItem.product)
            .load_only(Product.id, Product.name, Product.sku, raiseload=True),
        )
    )


async def get_order_detail(
    session: AsyncSession, *, order_id: int, customer_id: int
) -> OrderDetailResponse:
    stmt = _select_customer_orders(customer_id).where(Order.id == order_id)
    order = await session.scalar(stmt)
    if order is None:
        raise OrderNotFoundError(order_id)
    return OrderDetailResponse.model_validate(order)


async def list_order_history(
    session: AsyncSession,
    *,
    customer_id: int,
    limit: int,
    product_id: int | None = None,
    cursor: str | None = None,
) -> OrderHistoryPage:
    stmt = _select_customer_orders(customer_id)
    if product_id is not None:
        stmt = stmt.where(Order.items.any(OrderItem.product_id == product_id))
    if cursor is not None:
        position = OrderHistoryCursor.decode(
            cursor, customer_id=customer_id, product_id=product_id
        )
        stmt = stmt.where(
            tuple_(Order.created_at, Order.id)
            < tuple_(position.created_at, position.id)
        )

    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc()).limit(limit + 1)
    orders = (await session.scalars(stmt)).all()
    has_more = len(orders) > limit
    page = orders[:limit]
    next_cursor = None
    if has_more:
        last_order = page[-1]
        next_cursor = OrderHistoryCursor(
            created_at=last_order.created_at,
            id=last_order.id,
            customer_id=customer_id,
            product_id=product_id,
        ).encode()

    return OrderHistoryPage(
        items=[OrderDetailResponse.model_validate(order) for order in page],
        has_more=has_more,
        next_cursor=next_cursor,
    )
