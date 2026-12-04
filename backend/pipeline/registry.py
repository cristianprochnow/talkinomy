"""Carrega os departamentos numerados, que não são nomes válidos de módulo."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from pipeline.department import BaseDepartment
from shared.departments import DEPARTMENTS


def load_departments() -> list[BaseDepartment]:
    root = Path(__file__).resolve().parent / "departments"
    loaded: list[BaseDepartment] = []
    for spec in DEPARTMENTS:
        path = root / spec.folder / "department.py"
        module_name = f"talkinomy_department_{spec.id}"
        module_spec = importlib.util.spec_from_file_location(module_name, path)
        if module_spec is None or module_spec.loader is None:
            raise ImportError(f"Não foi possível carregar {path}")
        module = importlib.util.module_from_spec(module_spec)
        sys.modules[module_name] = module
        module_spec.loader.exec_module(module)
        department = module.DEPARTMENT
        if department.id != spec.id:
            raise RuntimeError(f"{path} registra {department.id}, esperado {spec.id}")
        loaded.append(department)
    return loaded
