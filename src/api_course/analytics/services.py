from datetime import UTC, datetime, time
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from api_course.analytics.schemas import (
    BestSellingProduct,
    SalesAnalyticsResponse,
    SalesQuery,
)
from api_course.orders.models import Order, OrderItem, OrderStatus
from api_course.products.models import Product

SUCCESSFUL_STATUSES = (
    OrderStatus.PAID,
    OrderStatus.PROCESSING,
    OrderStatus.SHIPPED,
    OrderStatus.DELIVERED,
)


async def get_sales_analytics(
    session: AsyncSession, query: SalesQuery
) -> SalesAnalyticsResponse:
    start_at = datetime.combine(query.start_date, time.min, tzinfo=UTC)
    end_at = datetime.combine(query.end_date, time.min, tzinfo=UTC)
    qualifying_orders = (
        select(Order.id)
        .where(
            Order.status.in_(SUCCESSFUL_STATUSES),
            Order.created_at >= start_at,
            Order.created_at < end_at,
        )
        .cte("qualifying_orders")
    )
    sales_lines = (
        select(
            OrderItem.product_id,
            OrderItem.quantity,
            (OrderItem.unit_price * OrderItem.quantity).label("revenue"),
        )
        .join(qualifying_orders, OrderItem.order_id == qualifying_orders.c.id)
        .cte("sales_lines")
    )
    totals = select(
        func.coalesce(func.sum(sales_lines.c.revenue), Decimal("0.00")).label(
            "sales_revenue"
        ),
        func.coalesce(func.sum(sales_lines.c.quantity), 0).label("units_sold"),
        select(func.count())
        .select_from(qualifying_orders)
        .scalar_subquery()
        .label("total_orders"),
    ).cte("sales_totals")

    product_sales = (
        select(
            sales_lines.c.product_id,
            func.sum(sales_lines.c.quantity).label("units_sold"),
        )
        .group_by(sales_lines.c.product_id)
        .subquery()
    )
    units_desc = product_sales.c.units_sold.desc()
    top_products = (
        select(
            product_sales.c.product_id,
            Product.name,
            product_sales.c.units_sold,
            func.dense_rank().over(order_by=units_desc).label("rank"),
        )
        .join(Product, Product.id == product_sales.c.product_id)
        .order_by(units_desc, product_sales.c.product_id)
        .limit(query.top_n)
        .subquery("top_products")
    )
    # One statement keeps totals and rankings on the same PostgreSQL snapshot.
    stmt = (
        select(
            totals.c.sales_revenue,
            totals.c.units_sold.label("total_units_sold"),
            totals.c.total_orders,
            top_products,
        )
        .select_from(totals.outerjoin(top_products, true()))
        .order_by(top_products.c.rank, top_products.c.product_id)
    )
    rows = (await session.execute(stmt)).all()
    summary = rows[0]
    average = (
        summary.sales_revenue / summary.total_orders
        if summary.total_orders
        else Decimal("0.00")
    )

    return SalesAnalyticsResponse(
        sales_revenue=summary.sales_revenue,
        total_orders=summary.total_orders,
        average_order_value=average.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        units_sold=summary.total_units_sold,
        best_selling_products=[
            BestSellingProduct(
                product_id=row.product_id,
                name=row.name,
                units_sold=row.units_sold,
                rank=row.rank,
            )
            for row in rows
            if row.product_id is not None
        ],
    )
