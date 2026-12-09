from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Any, List
from zoneinfo import ZoneInfo

async def calculate_monthly_revenue(
    property_id: str,
    tenant_id: str,
    month: int,
    year: int,
    db_session,
) -> Dict[str, Any]:
    """
    Calculates revenue for a specific month.
    """

    start_date = datetime(year, month, 1)
    if month < 12:
        end_date = datetime(year, month + 1, 1)
    else:
        end_date = datetime(year + 1, 1, 1)

    from sqlalchemy import text

    timezone_result = await db_session.execute(
        text("""
            SELECT timezone
            FROM properties
            WHERE id = :property_id AND tenant_id = :tenant_id
        """),
        {"property_id": property_id, "tenant_id": tenant_id},
    )
    property_row = timezone_result.fetchone()
    if property_row is None:
        raise ValueError("Property timezone is unavailable for this tenant.")

    property_timezone = ZoneInfo(property_row.timezone)
    start_date = start_date.replace(tzinfo=property_timezone)
    end_date = end_date.replace(tzinfo=property_timezone)

    query = text("""
        SELECT COALESCE(SUM(total_amount), 0) as total,
               COUNT(*) as reservation_count
        FROM reservations
        WHERE property_id = :property_id
          AND tenant_id = :tenant_id
          AND check_in_date >= :start_date
          -- Keep the first instant of the next month out of this total.
          AND check_in_date < :end_date
    """)
    result = await db_session.execute(query, {
        "property_id": property_id,
        "tenant_id": tenant_id,
        "start_date": start_date,
        "end_date": end_date,
    })

    row = result.fetchone()
    total_revenue = Decimal(str(row.total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "total": total_revenue,
        "count": row.reservation_count,
    }

async def calculate_total_revenue(property_id: str, tenant_id: str, db_session) -> Dict[str, Any]:
    """
    Aggregates revenue from database.
    """
    from sqlalchemy import text

    query = text("""
        SELECT
            property_id,
            SUM(total_amount) as total_revenue,
            COUNT(*) as reservation_count
        FROM reservations
        WHERE property_id = :property_id AND tenant_id = :tenant_id
        GROUP BY property_id
    """)

    result = await db_session.execute(query, {
        "property_id": property_id,
        "tenant_id": tenant_id,
    })
    row = result.fetchone()
    if row:
        # Before: float rounding could turn 1.005 into 1.00.
        # Now: Decimal ROUND_HALF_UP rounds 1.005 to 1.01.
        total_revenue = Decimal(str(row.total_revenue)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        count = row.reservation_count
    else:
        total_revenue = Decimal("0.00")
        count = 0

    return {
        "property_id": property_id,
        "tenant_id": tenant_id,
        "total": str(total_revenue),
        "currency": "USD",
        "count": count,
    }
