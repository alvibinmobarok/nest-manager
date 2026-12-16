"""Foundation, module registry (Aryan Ahmad Sharar): charge, dues and income providers."""

import uuid
from datetime import date
from decimal import Decimal


def test_providers_are_collected_and_isolated(db):
    from app.core import registry

    tenant_id, other_id = uuid.uuid4(), uuid.uuid4()

    @registry.register_charge_provider("test-extra")
    def key_copies(_db, tenant_id_for_charge, start, end):
        if tenant_id_for_charge != tenant_id:
            return []
        return [registry.Charge(category="other", description="Key copy", amount=Decimal("150"), source_type="test")]

    @registry.register_income_provider("test-income")
    def income(_db, property_id, start, end):
        return Decimal("1000")

    try:
        nov, dec = date(2026, 11, 1), date(2026, 12, 1)
        assert [c.description for c in registry.collect_charges(db, tenant_id, nov, dec) if c.source_type == "test"] == ["Key copy"]
        assert not [c for c in registry.collect_charges(db, other_id, nov, dec) if c.source_type == "test"]
        assert registry.income_between(db, None, nov, dec) >= Decimal("1000")
        assert "test-extra" in registry.describe()["charge_providers"]
    finally:  # providers are global: leave none behind for other tests
        registry._charge_providers.pop("test-extra", None)
        registry._income_providers.pop("test-income", None)
