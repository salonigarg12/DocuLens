import importlib
import pkgutil
from pathlib import Path

from app.database import Base

_pkg_dir = Path(__file__).resolve().parent
for _, module_name, _ in pkgutil.iter_modules([str(_pkg_dir)]):
    if not module_name.startswith("_"):
        importlib.import_module(f"{__name__}.{module_name}")

__all__ = ["Base"]