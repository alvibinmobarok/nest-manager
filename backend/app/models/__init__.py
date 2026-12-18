"""Model layer. Every module in this package is imported automatically, so a new model
file only has to be added to the folder; no shared file needs editing."""

import importlib
import pkgutil

from app.core.database import Base

for _module in pkgutil.iter_modules(__path__):
    importlib.import_module(f"{__name__}.{_module.name}")

__all__ = ["Base"]
