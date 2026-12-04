"""Base dos departamentos e limpeza dos artefatos parciais na retomada."""

from __future__ import annotations

import shutil
from pathlib import Path

from shared.departments import partial_paths


class BaseDepartment:
    id: str

    def clean_partial(self, root: Path) -> None:
        for relative in partial_paths(self.id):
            path = root / relative
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            elif path.exists():
                path.unlink()

    def maybe_fail_stub(self, department_id: str, configured: str) -> None:
        if configured.strip() == department_id:
            raise RuntimeError("Falha simulada para teste.")
