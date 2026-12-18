"""In-process event bus (Observer pattern).

Modules publish domain events ("booking.approved", "invoice.generated", ...) without
knowing who listens. Other modules subscribe. For example the notification system
(feature 18) listens to every event that carries a title and message, and the waitlist
(feature 2) listens for "allocation.released".

This keeps the 20 features loosely coupled: a module can be added to the repository
later and simply starts receiving the events it subscribes to.

Handlers run inside the caller's database transaction (so a notification is saved
together with the change that caused it) but inside a SAVEPOINT, so a failing handler
is logged and rolled back without breaking the main operation.
"""

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

log = logging.getLogger("nestmanager.events")


@dataclass
class Event:
    name: str
    payload: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.payload.get(key, default)


Handler = Callable[[Session, Event], None]
_handlers: dict[str, list[Handler]] = defaultdict(list)


def subscribe(*event_names: str) -> Callable[[Handler], Handler]:
    """Decorator: register a handler for one or more event names ("*" = every event)."""

    def decorator(fn: Handler) -> Handler:
        for name in event_names:
            if fn not in _handlers[name]:
                _handlers[name].append(fn)
        return fn

    return decorator


def publish(db: Session, name: str, **payload: Any) -> Event:
    """Publish an event to every subscriber, each in its own SAVEPOINT."""
    event = Event(name=name, payload=payload)
    for handler in list(_handlers.get(name, [])) + list(_handlers.get("*", [])):
        try:
            with db.begin_nested():
                handler(db, event)
        except Exception:  # noqa: BLE001
            log.exception("Event handler %s failed for %s", getattr(handler, "__name__", handler), name)
    return event


def announce(
    db: Session,
    name: str,
    *,
    title: str,
    message: str,
    recipients: list | tuple = (),
    audience: dict[str, Any] | None = None,
    link: str | None = None,
    category: str = "general",
    priority: str = "normal",
    dedupe_key: str | None = None,
    actor_id: Any = None,
    **data: Any,
) -> Event:
    """Publish an event that people should be told about.

    `recipients` are user ids; `audience` selects people by role, e.g.
    {"roles": ["manager", "owner"], "property_id": ...}. The notification module
    (feature 18) turns this into notifications; without it, the event is still published.
    """
    notification = {
        "title": title, "message": message, "recipients": [r for r in recipients if r], "audience": audience,
        "link": link, "category": category, "priority": priority, "dedupe_key": dedupe_key, "actor_id": actor_id,
    }
    return publish(db, name, notification=notification, **data)


def subscribers(name: str) -> list[Handler]:
    return list(_handlers.get(name, []))
