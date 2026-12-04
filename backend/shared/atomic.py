"""Leitura e escrita atômica de Markdown com frontmatter YAML."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from filelock import FileLock


def split_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end: int | None = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            end = index
            break
    if end is None:
        raise ValueError("Frontmatter sem fechamento")
    raw = "\n".join(lines[1:end])
    body = "\n".join(lines[end + 1 :]).lstrip("\n")
    loaded = yaml.safe_load(raw) or {}
    if not isinstance(loaded, dict):
        raise ValueError("Frontmatter precisa ser um mapa YAML")
    return loaded, body


def dump_markdown(data: dict, body: str) -> str:
    raw = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    return f"---\n{raw}---\n\n{body.rstrip()}\n"


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def lock_for(path: Path, timeout: float = 30) -> FileLock:
    return FileLock(str(path.with_name(f"{path.name}.lock")), timeout=timeout)
