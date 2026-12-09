from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Dict, Any
from app.core.database_pool import DatabasePool
from app.services.cache import get_revenue_summary
from app.services.reservations import calculate_monthly_revenue
from app.core.auth import authenticate_request as get_current_user

router = APIRouter()

@router.get("/dashboard/summary")
async def get_dashboard_summary(
    property_id: str,
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=1, le=9999),
    current_user: dict = Depends(get_current_user)
) -> Dict[str, Any]:
    
    tenant_id = getattr(current_user, "tenant_id", "default_tenant") or "default_tenant"

    if (month is None) != (year is None):
        raise HTTPException(status_code=400, detail="Provide both month and year.")

    if month is not None and year is not None:
        db_pool = DatabasePool()
        try:
            await db_pool.initialize()
            if db_pool.session_factory is None:
                raise RuntimeError("Database pool is not available.")
            async with await db_pool.get_session() as db_session:
                monthly_data = await calculate_monthly_revenue(
                    property_id,
                    tenant_id,
                    month,
                    year,
                    db_session,
                )
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        finally:
            await db_pool.close()

        return {
            "property_id": property_id,
            "total_revenue": float(monthly_data["total"]),
            "currency": "USD",
            "reservations_count": monthly_data["count"],
        }
    
    revenue_data = await get_revenue_summary(property_id, tenant_id)
    
    total_revenue_float = float(revenue_data['total'])
    
    return {
        "property_id": revenue_data['property_id'],
        "total_revenue": total_revenue_float,
        "currency": revenue_data['currency'],
        "reservations_count": revenue_data['count']
    }
