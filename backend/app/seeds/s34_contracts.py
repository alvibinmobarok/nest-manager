"""Demo tenancy contracts (feature 7 - Alvi Bin Mobarok)."""

from datetime import timedelta

from app.core import timeutils
from app.core.config import settings
from app.models.base import money
from app.models.contract import TenancyContract
from app.schemas.contract import ContractCreate
from app.services.contract_service import ContractService

ORDER = 34


def run(db, ctx) -> None:
    svc = ContractService(db)
    users = ctx["users"]
    contracts = {}
    for key, alloc in ctx.get("tenancies", {}).items():
        prop = alloc.bed.room.property
        rent = alloc.monthly_rent
        deposit = money(rent * settings.deposit_months)
        c = TenancyContract(
            tenant_id=alloc.tenant_id, allocation_id=alloc.id, bed_id=alloc.bed_id, property_id=prop.id,
            start_date=alloc.start_date, end_date=alloc.end_date, monthly_rent=rent, deposit_amount=deposit, notice_period_days=30,
            terms=svc._terms(prop, rent, deposit, 30, None), status="active", reminders_sent=[],
            accepted_at=timeutils.local_datetime(alloc.start_date - timedelta(days=3), timeutils.local_now().time()),
            accepted_name=alloc.tenant.full_name, created_by_id=prop.manager_id or users["owner"].id,
        )
        db.add(c)
        db.flush()
        db.refresh(c)
        svc.generate_pdf(c)
        contracts[key] = c
    booking = ctx.get("nabila_booking")
    if booking is not None and booking.allocation_id:
        contracts["nabila"] = svc.create(users["manager"], ContractCreate(allocation_id=booking.allocation_id, extra_terms="Room painted before move-in."))
    ctx["contracts"] = contracts
