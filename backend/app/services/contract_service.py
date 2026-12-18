"""Feature 7 - Tenancy Contracts & Renewal Management (Alvi Bin Mobarok).

* The manager turns a reserved bed (an approved/confirmed booking) into a contract with
  rent, deposit, duration and house rules; a PDF is generated with ReportLab and stored.
* The tenant reads it and accepts digitally by typing their full name. Acceptance makes
  the tenancy active (the bed allocation becomes "active", so billing starts).
* A daily job reminds tenants and managers 30 and 7 days before expiry.
* Tenants request renewals; on approval the bed is extended (if nobody else booked it),
  the contract end date moves, and a new PDF version is issued.
"""

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import events, timeutils
from app.core.config import settings
from app.core.errors import BadRequest, Conflict, Forbidden, NotFound
from app.core.permissions import ensure_can_manage, managed_property_ids
from app.core.scheduler import scheduled_job
from app.core.storage import file_url, get_storage
from app.models.allocation import BedAllocation
from app.models.base import money
from app.models.contract import ContractRenewal, TenancyContract
from app.models.property import Bed, Room
from app.models.user import Owner, User
from app.schemas.contract import ContractCreate, RenewalCreate, RenewalDecision
from app.services.allocation_service import AllocationService
from app.services.contract_pdf import build_contract_pdf, fmt_money

BUCKET = "contracts"
OPEN_STATUSES = ("pending_acceptance", "active")


class ContractService:
    def __init__(self, db: Session):
        self.db = db
        self.allocations = AllocationService(db)

    # ---- queries ---------------------------------------------------------------------
    def get_for(self, user: User, contract_id: uuid.UUID) -> TenancyContract:
        contract = self.db.get(TenancyContract, contract_id)
        if contract is None or (user.role == "tenant" and contract.tenant_id != user.id):
            raise NotFound("Contract not found.")
        if user.role in ("manager", "owner"):
            ensure_can_manage(self.db, user, contract.property_id)
        elif user.role != "tenant":
            raise Forbidden("Not allowed.")
        return contract

    def list_for(self, user: User, status: str | None = None) -> list[TenancyContract]:
        stmt = select(TenancyContract).order_by(TenancyContract.created_at.desc())
        if user.role == "tenant":
            stmt = stmt.where(TenancyContract.tenant_id == user.id)
        elif user.role in ("owner", "manager"):
            ids = managed_property_ids(self.db, user)
            if ids is not None:
                stmt = stmt.where(TenancyContract.property_id.in_(ids))
        else:
            raise Forbidden("Not allowed.")
        rows = list(self.db.scalars(stmt))
        if status == "expiring":
            return [c for c in rows if c.is_expiring(30)]
        if status:
            return [c for c in rows if c.status == status]
        return rows

    def contract_for_allocation(self, allocation_id: uuid.UUID) -> TenancyContract | None:
        return self.db.scalar(select(TenancyContract).where(
            TenancyContract.allocation_id == allocation_id, TenancyContract.status.in_(OPEN_STATUSES + ("expired",))
        ))

    def active_for_tenant(self, tenant_id: uuid.UUID) -> TenancyContract | None:
        return self.db.scalar(select(TenancyContract).where(
            TenancyContract.tenant_id == tenant_id, TenancyContract.status == "active"
        ).order_by(TenancyContract.start_date.desc()))

    def pending_allocations(self, manager: User) -> list[dict]:
        """Reserved beds (approved/confirmed bookings) that do not have a contract yet."""
        stmt = select(BedAllocation).join(Bed).join(Room).where(BedAllocation.status == "reserved").order_by(BedAllocation.start_date)
        ids = managed_property_ids(self.db, manager)
        if ids is not None:
            stmt = stmt.where(Room.property_id.in_(ids))
        out = []
        for alloc in self.db.scalars(stmt):
            if self.db.scalar(select(TenancyContract.id).where(TenancyContract.allocation_id == alloc.id, TenancyContract.status.in_(OPEN_STATUSES))):
                continue
            out.append({
                "allocation_id": alloc.id, "tenant": alloc.tenant, "bed_label": alloc.bed.label,
                "property_name": alloc.bed.room.property.name, "start_date": alloc.start_date, "end_date": alloc.end_date,
                "monthly_rent": alloc.monthly_rent, "suggested_deposit": money(alloc.monthly_rent * settings.deposit_months),
            })
        return out

    # ---- create / accept ---------------------------------------------------------------
    def create(self, manager: User, data: ContractCreate) -> TenancyContract:
        alloc = self.db.get(BedAllocation, data.allocation_id)
        if alloc is None:
            raise NotFound("Reservation not found.")
        property_id = alloc.bed.room.property_id
        ensure_can_manage(self.db, manager, property_id)
        if alloc.status != "reserved":
            raise Conflict("A contract can only be made for a reserved bed (an approved booking).")
        if self.db.scalar(select(TenancyContract.id).where(TenancyContract.allocation_id == alloc.id, TenancyContract.status.in_(OPEN_STATUSES))):
            raise Conflict("This reservation already has a contract.")
        rent = data.monthly_rent or alloc.monthly_rent
        if rent != alloc.monthly_rent:
            alloc.monthly_rent = rent
        deposit = data.deposit_amount if data.deposit_amount is not None else money(rent * settings.deposit_months)
        contract = TenancyContract(
            tenant_id=alloc.tenant_id, allocation_id=alloc.id, bed_id=alloc.bed_id, property_id=property_id,
            start_date=alloc.start_date, end_date=alloc.end_date, monthly_rent=rent, deposit_amount=deposit,
            notice_period_days=data.notice_period_days, created_by_id=manager.id, reminders_sent=[],
            terms=self._terms(alloc.bed.room.property, rent, deposit, data.notice_period_days, data.extra_terms),
        )
        self.db.add(contract)
        self.db.flush()
        self.db.refresh(contract)
        self.generate_pdf(contract)
        events.announce(
            self.db, "contract.created", title="Your tenancy contract is ready",
            message=f"Please review and accept the contract for {contract.bed.label} "
                    f"({contract.start_date} to {contract.end_date}, {fmt_money(rent)}/month).",
            recipients=[contract.tenant_id], link=f"/contracts/{contract.id}", category="contract", priority="high",
            actor_id=manager.id, contract_id=contract.id,
        )
        return contract

    def accept(self, tenant: User, contract_id: uuid.UUID, typed_name: str) -> TenancyContract:
        contract = self.get_for(tenant, contract_id)
        alloc = self.db.get(BedAllocation, contract.allocation_id)
        if alloc is None or alloc.status != "reserved":
            raise Conflict("The reserved bed for this contract is no longer available.")
        contract.accept(typed_name)
        self.allocations.activate(alloc)
        self.generate_pdf(contract)
        events.announce(
            self.db, "contract.accepted", title="Contract accepted",
            message=f"{tenant.full_name} accepted the contract for {contract.bed.label}. Schedule the check-in.",
            audience={"roles": ["manager", "owner"], "property_id": contract.property_id},
            link=f"/contracts/{contract.id}", category="contract", actor_id=tenant.id, contract_id=contract.id,
        )
        return contract

    def decline(self, tenant: User, contract_id: uuid.UUID, reason: str) -> TenancyContract:
        contract = self.get_for(tenant, contract_id)
        if contract.status != "pending_acceptance":
            raise Conflict("Only a contract waiting for acceptance can be declined.")
        contract.status, contract.decline_reason = "cancelled", reason.strip()
        self.db.flush()
        events.announce(
            self.db, "contract.declined", title="Contract declined",
            message=f"{tenant.full_name} declined the contract: {contract.decline_reason}",
            audience={"roles": ["manager", "owner"], "property_id": contract.property_id},
            link=f"/contracts/{contract.id}", category="contract", actor_id=tenant.id,
        )
        return contract

    def generate_pdf(self, contract: TenancyContract) -> str:
        owner = self.db.scalar(select(Owner).limit(1))
        pdf = build_contract_pdf(contract, owner.organization_name if owner else None)
        path = f"{contract.tenant_id}/{contract.id}-v{contract.version}.pdf"
        get_storage().upload(BUCKET, path, pdf, "application/pdf")
        contract.pdf_path = path
        self.db.flush()
        return path

    def pdf_url(self, user: User, contract_id: uuid.UUID) -> str | None:
        contract = self.get_for(user, contract_id)
        return file_url(BUCKET, contract.pdf_path, 600)

    # ---- renewals --------------------------------------------------------------------
    def request_renewal(self, tenant: User, contract_id: uuid.UUID, data: RenewalCreate) -> ContractRenewal:
        contract = self.get_for(tenant, contract_id)
        if contract.status != "active":
            raise Conflict("Only an active contract can be renewed.")
        if data.proposed_end_date <= contract.end_date:
            raise BadRequest("The new end date must be after the current end date.")
        if any(r.status == "pending" for r in contract.renewals):
            raise Conflict("A renewal request is already waiting for a decision.")
        renewal = ContractRenewal(contract_id=contract.id, requested_by_id=tenant.id, proposed_end_date=data.proposed_end_date, note=data.note)
        renewal.request()
        self.db.add(renewal)
        self.db.flush()
        events.announce(
            self.db, "renewal.requested", title="Contract renewal request",
            message=f"{tenant.full_name} wants to extend {contract.bed.label} until {data.proposed_end_date}.",
            audience={"roles": ["manager", "owner"], "property_id": contract.property_id},
            link=f"/contracts/{contract.id}", category="contract", actor_id=tenant.id,
        )
        return renewal

    def decide_renewal(self, manager: User, renewal_id: uuid.UUID, data: RenewalDecision) -> ContractRenewal:
        renewal = self.db.get(ContractRenewal, renewal_id)
        if renewal is None:
            raise NotFound("Renewal not found.")
        contract = renewal.contract
        ensure_can_manage(self.db, manager, contract.property_id)
        if not data.approve:
            if not data.reason or len(data.reason.strip()) < 3:
                raise BadRequest("Give a reason for rejecting the renewal.")
            renewal.reject(manager.id, data.reason.strip())
            self.db.flush()
            events.announce(
                self.db, "renewal.rejected", title="Renewal not approved",
                message=f"Your renewal request was not approved: {renewal.decision_reason}",
                recipients=[contract.tenant_id], link=f"/contracts/{contract.id}", category="contract", actor_id=manager.id,
            )
            return renewal
        if contract.status != "active":
            raise Conflict("The contract is no longer active.")
        alloc = self.allocations.get(contract.allocation_id)
        new_rent = data.new_monthly_rent
        old_end = contract.end_date
        if new_rent is None or new_rent == alloc.monthly_rent:
            self.allocations.extend(alloc, renewal.proposed_end_date)
        else:
            # New rent from the old end date: a follow-on allocation keeps billing exact.
            follow = self.allocations.reserve(
                alloc.bed_id, contract.tenant_id, old_end, renewal.proposed_end_date, new_rent,
                source="renewal", source_id=renewal.id, status="active",
            )
            contract.allocation_id = follow.id
            contract.monthly_rent = new_rent
        renewal.approve(manager.id, new_rent)
        contract.end_date = renewal.proposed_end_date
        contract.version += 1
        contract.reminders_sent = []
        contract.terms += f"\nRenewal (version {contract.version}): term extended from {old_end} to {contract.end_date}" + (
            f"; rent from {old_end} is {fmt_money(new_rent)} per month." if new_rent else "."
        )
        self.db.flush()
        self.generate_pdf(contract)
        events.announce(
            self.db, "renewal.approved", title="Contract renewed",
            message=f"Your stay in {contract.bed.label} is extended until {contract.end_date}.",
            recipients=[contract.tenant_id], link=f"/contracts/{contract.id}", category="contract", actor_id=manager.id,
        )
        return renewal

    # ---- lifecycle -------------------------------------------------------------------
    def terminate(self, contract: TenancyContract, on: date, reason: str) -> None:
        contract.terminate(on, reason)
        self.db.flush()

    def send_expiry_reminders(self) -> int:
        today = timeutils.today()
        sent = 0
        for contract in self.db.scalars(select(TenancyContract).where(TenancyContract.status == "active")):
            days_left = (contract.end_date - today).days
            for threshold in settings.reminder_days:
                if 0 <= days_left <= threshold and threshold not in (contract.reminders_sent or []):
                    has_renewal = any(r.status in ("pending", "approved") and r.proposed_end_date > contract.end_date for r in contract.renewals)
                    events.announce(
                        self.db, "contract.expiring", title=f"Contract ends in {days_left} days",
                        message=f"The contract for {contract.bed.label} ({contract.tenant.full_name}) ends on {contract.end_date}."
                                + ("" if has_renewal else " Request a renewal or plan the move-out."),
                        recipients=[contract.tenant_id], audience={"roles": ["manager"], "property_id": contract.property_id},
                        link=f"/contracts/{contract.id}", category="contract", priority="high",
                        dedupe_key=f"contract-{contract.id}-{contract.end_date}-{threshold}",
                    )
                    contract.reminders_sent = [*(contract.reminders_sent or []), threshold]
                    sent += 1
                    break
        self.db.flush()
        return sent

    def mark_expired(self) -> int:
        today = timeutils.today()
        rows = list(self.db.scalars(select(TenancyContract).where(TenancyContract.status == "active", TenancyContract.end_date < today)))
        for c in rows:
            c.status = "expired"
        self.db.flush()
        return len(rows)

    # ---- helpers -----------------------------------------------------------------
    @staticmethod
    def _terms(prop, rent: Decimal, deposit: Decimal, notice: int, extra: str | None) -> str:
        lines = [
            f"Rent of {fmt_money(rent)} per month is billed monthly by NestManager and is due by day {settings.invoice_due_day} of the following month.",
            f"A security deposit of {fmt_money(deposit)} is collected at check-in and refunded at move-out after deductions for damages and unpaid dues.",
            f"The tenant gives at least {notice} days of written notice before moving out early.",
            "Late payments are charged according to the property's late-payment rules.",
            "The room and its furniture are inspected at check-in and at move-out; damage beyond normal wear is charged.",
            "Utilities (electricity, water, gas) are shared among the occupants of the room by days of stay.",
        ]
        lines += [f"House rule: {rule}" for rule in prop.rules_list]
        if extra:
            lines += [line.strip() for line in extra.splitlines() if line.strip()]
        return "\n".join(lines)

    def to_out(self, c: TenancyContract, include_url: bool = True) -> dict:
        display = "expiring" if c.is_expiring(30) else c.status
        return {
            "id": c.id, "status": c.status, "display_status": display, "tenant": c.tenant, "property_id": c.property_id,
            "property_name": c.property.name, "bed_label": c.bed.label, "allocation_id": c.allocation_id,
            "start_date": c.start_date, "end_date": c.end_date, "days_left": c.days_left, "monthly_rent": c.monthly_rent,
            "deposit_amount": c.deposit_amount, "notice_period_days": c.notice_period_days, "terms": c.terms,
            "version": c.version, "accepted_at": c.accepted_at, "accepted_name": c.accepted_name,
            "decline_reason": c.decline_reason, "terminated_at": c.terminated_at, "termination_reason": c.termination_reason,
            "created_at": c.created_at, "renewals": list(c.renewals),
            "pdf_url": file_url(BUCKET, c.pdf_path, 600) if include_url else None,
        }


@events.subscribe("allocation.transferred")
def _follow_transfer(db: Session, event: events.Event) -> None:
    """When a tenant is moved to another bed (feature 5), update the contract and its PDF."""
    contract = db.scalar(select(TenancyContract).where(
        TenancyContract.allocation_id == event.get("old_allocation_id"), TenancyContract.status.in_(OPEN_STATUSES)
    ))
    if contract is None:
        return
    new_bed = db.get(Bed, event.get("new_bed_id"))
    contract.allocation_id = event.get("new_allocation_id")
    contract.bed_id = new_bed.id
    contract.monthly_rent = event.get("new_rent")
    contract.version += 1
    contract.terms += f"\nTransfer (version {contract.version}): from {event.get('effective_date')} the tenant occupies {new_bed.label} at {fmt_money(event.get('new_rent'))} per month."
    db.flush()
    db.refresh(contract)
    ContractService(db).generate_pdf(contract)


@scheduled_job("contracts.expiry_reminders", "Remind tenants and managers before contracts end", hour=9, minute=0)
def expiry_reminders_job(db: Session) -> dict:
    return {"reminders": ContractService(db).send_expiry_reminders()}


@scheduled_job("contracts.mark_expired", "Mark contracts past their end date as expired", hour=0, minute=30)
def mark_expired_job(db: Session) -> dict:
    return {"expired": ContractService(db).mark_expired()}
