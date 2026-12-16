"""Extension points shared between modules (plug-in registries).

Billing (feature 11) must add meal charges (feature 14) and rule-violation fines
(feature 20) to each monthly invoice, and deposit settlement (feature 8) must know a
tenant's unpaid dues (features 11-12). Instead of importing each other directly, modules
register small provider functions here. If a module is not in the repository yet, its
provider is simply absent and the others keep working.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session


@dataclass
class Charge:
    """One line that a provider wants on a tenant's invoice."""

    category: str  # e.g. "meal", "fine"
    description: str
    amount: Decimal
    source_type: str
    source_id: str | None = None
    quantity: Decimal = Decimal("1")
    # Called after the line is saved, so the provider can mark its records as billed.
    on_billed: Callable[[Session, UUID], None] | None = field(default=None, repr=False)


ChargeProvider = Callable[[Session, UUID, date, date], list[Charge]]
DuesProvider = Callable[[Session, UUID], Decimal]
IncomeProvider = Callable[[Session, UUID | None, date, date], Decimal]

_charge_providers: dict[str, ChargeProvider] = {}
_dues_providers: dict[str, DuesProvider] = {}
_income_providers: dict[str, IncomeProvider] = {}


def register_charge_provider(name: str) -> Callable[[ChargeProvider], ChargeProvider]:
    def decorator(fn: ChargeProvider) -> ChargeProvider:
        _charge_providers[name] = fn
        return fn

    return decorator


def register_dues_provider(name: str) -> Callable[[DuesProvider], DuesProvider]:
    def decorator(fn: DuesProvider) -> DuesProvider:
        _dues_providers[name] = fn
        return fn

    return decorator


def register_income_provider(name: str) -> Callable[[IncomeProvider], IncomeProvider]:
    def decorator(fn: IncomeProvider) -> IncomeProvider:
        _income_providers[name] = fn
        return fn

    return decorator


def collect_charges(db: Session, tenant_id: UUID, period_start: date, period_end: date) -> list[Charge]:
    """Charges from every registered provider for [period_start, period_end)."""
    charges: list[Charge] = []
    for name in sorted(_charge_providers):
        charges.extend(_charge_providers[name](db, tenant_id, period_start, period_end))
    return charges


def outstanding_dues(db: Session, tenant_id: UUID) -> Decimal:
    total = Decimal("0")
    for fn in _dues_providers.values():
        total += Decimal(fn(db, tenant_id))
    return total


def income_between(db: Session, property_id: UUID | None, start: date, end: date) -> Decimal:
    total = Decimal("0")
    for fn in _income_providers.values():
        total += Decimal(fn(db, property_id, start, end))
    return total


def has_income_provider() -> bool:
    return bool(_income_providers)


def describe() -> dict[str, Any]:
    return {
        "charge_providers": sorted(_charge_providers),
        "dues_providers": sorted(_dues_providers),
        "income_providers": sorted(_income_providers),
    }
