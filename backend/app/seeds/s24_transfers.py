"""Demo room-transfer request (feature 5 - Sahid Hasan Mitul)."""

from datetime import timedelta

from app.core import timeutils
from app.schemas.transfer import TransferCreate
from app.services.transfer_service import TransferService

ORDER = 24


def run(db, ctx) -> None:
    target = ctx["rooms"][("green", "301")].beds[0]
    TransferService(db).request(ctx["users"]["arif"], TransferCreate(
        to_bed_id=target.id, effective_date=timeutils.today() + timedelta(days=10), reason="I work night shifts and need a single room.",
    ))
