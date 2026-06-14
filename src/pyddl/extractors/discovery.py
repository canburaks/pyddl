"""Configured package discovery."""

from __future__ import annotations

import importlib
import pkgutil


def import_model_packages(package_names: tuple[str, ...]) -> None:
    for package_name in package_names:
        module = importlib.import_module(package_name)
        package_path = getattr(module, "__path__", None)
        if package_path is None:
            continue
        prefix = f"{module.__name__}."
        for module_info in pkgutil.walk_packages(package_path, prefix=prefix):
            importlib.import_module(module_info.name)
