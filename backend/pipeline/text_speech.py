"""Converte o resumo Markdown em trechos faláveis."""

from __future__ import annotations

import re


def markdown_to_sections(markdown: str, language: str) -> list[str]:
    without_code = re.sub(r"```.*?```", _code_note(language), markdown, flags=re.DOTALL)
    without_code = re.sub(r"`([^`]+)`", r"\1", without_code)
    lines = []
    for line in without_code.splitlines():
        stripped = line.strip()
        if _is_table_line(stripped):
            continue
        if stripped.startswith("!["):
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            title = _inline(heading.group(2))
            if title:
                lines.append("")
                lines.append(title + ".")
            continue
        if not stripped or stripped in {"---", "***"}:
            continue
        if stripped.startswith(("- ", "* ")):
            stripped = stripped[2:]
        stripped = re.sub(r"^\d+\.\s+", "", stripped)
        lines.append(_inline(stripped))
    paragraphs = _paragraphs("\n".join(lines))
    if not paragraphs:
        fallback = "Resumo indisponível." if language == "pt-br" else "Summary unavailable."
        return [fallback]
    return _pack(paragraphs, limit=1600)


def _code_note(language: str) -> str:
    if language == "pt-br":
        return " Trecho de código omitido na narração. "
    return " Code excerpt omitted from the narration. "


def _is_table_line(line: str) -> bool:
    if not line:
        return False
    if re.fullmatch(r"\|?[\s:-]+\|[\s|:-]*", line):
        return True
    return line.count("|") >= 2


def _inline(text: str) -> str:
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("__", "").replace("*", "").replace("_", "")
    text = text.replace("#", "")
    return re.sub(r"\s+", " ", text).strip()


def _paragraphs(text: str) -> list[str]:
    blocks = [re.sub(r"\s+", " ", block).strip() for block in re.split(r"\n\s*\n", text)]
    return [block for block in blocks if block]


def _pack(paragraphs: list[str], limit: int) -> list[str]:
    packed: list[str] = []
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) > limit:
            if current:
                packed.append(current)
                current = ""
            for start in range(0, len(paragraph), limit):
                packed.append(paragraph[start : start + limit].strip())
            continue
        candidate = f"{current} {paragraph}".strip()
        if len(candidate) > limit and current:
            packed.append(current)
            current = paragraph
        else:
            current = candidate
    if current:
        packed.append(current)
    return packed
