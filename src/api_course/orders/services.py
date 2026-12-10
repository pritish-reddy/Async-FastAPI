from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api_course.inventory import services
from api_course.orders.models import Order, OrderItem, OrderStatus
from api_course.orders.schemas import OrderCreate, OrderResponse
from api_course.products.exceptions import ProductNotFoundError
from api_course.products.models import Product


async def create_order(
    payload: OrderCreate, user_id: int, session: AsyncSession
) -> OrderResponse:
    qty_by_product: dict[int, int] = {}
    for item in payload.items:
        qty_by_product[item.product_id] = (
            qty_by_product.get(item.product_id, 0) + item.quantity
        )

    sorted_ids = sorted(qty_by_product.keys())

    async with session.begin():
        product_stmt = select(Product).where(
            Product.id.in_(sorted_ids), Product.is_active.is_(True)
        ).order_by(Product.id.asc()).with_for_update()
        
        products = {
            p.id: p for p in (await session.execute(product_stmt)).scalars().all()
        }

        if len(products) != len(sorted_ids):
            missing = sorted(set(sorted_ids) - set(products.keys()))
            raise ProductNotFoundError(missing[0])

        total_amount = Decimal("0.00")

        for product_id in sorted_ids:
            requested_qty = qty_by_product[product_id]
            await services.deduct_stock(
                session=session,
                product_id=product_id,
                quantity=requested_qty,
            )
            total_amount += products[product_id].price * requested_qty

        order = Order(
            user_id=user_id,
            status=OrderStatus.PENDING,
            total_amount=total_amount,
        )

        session.add(order)
        await session.flush()

        for product_id in sorted_ids:
            session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product_id,
                    quantity=qty_by_product[product_id],
                    unit_price=products[product_id].price,
                )
            )

        await session.refresh(order)
        return OrderResponse.model_validate(order)
