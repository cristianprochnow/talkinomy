"""Catálogo dos nove departamentos. A API grava o plano antes do worker existir."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DepartmentSpec:
    id: str
    title: str
    description: str
    folder: str


DEPARTMENTS: tuple[DepartmentSpec, ...] = (
    DepartmentSpec(
        id="media_extractor",
        title="Extração de mídia",
        description=(
            "Extrai o áudio em WAV 16 kHz mono e os frames de troca de slide "
            "com timestamp, descartando quadros quase idênticos."
        ),
        folder="01_media_extractor",
    ),
    DepartmentSpec(
        id="audio_transcriber",
        title="Transcrição",
        description=(
            "Transcreve o áudio com faster-whisper, filtro de silêncio e "
            "timestamps, gerando SRT e JSON no idioma do vídeo."
        ),
        folder="02_audio_transcriber",
    ),
    DepartmentSpec(
        id="slide_analyzer",
        title="Leitura dos slides",
        description=(
            "Lê cada slide com o modelo de visão, preservando texto, tabelas, "
            "código e a descrição dos diagramas ligados ao timestamp."
        ),
        folder="03_slide_analyzer",
    ),
    DepartmentSpec(
        id="content_organizer",
        title="Síntese do conteúdo",
        description=(
            "Alinha fala e slides, resume cada janela temporal e consolida "
            "o material com o plano estruturado da apresentação."
        ),
        folder="04_content_organizer",
    ),
    DepartmentSpec(
        id="markdown_builder",
        title="Resumo em Markdown",
        description=(
            "Monta o resumo hierárquico final e confere título, seções e "
            "que o arquivo resumo.md ficou gravado."
        ),
        folder="05_markdown_builder",
    ),
    DepartmentSpec(
        id="illustration_gen",
        title="Ilustrações",
        description=(
            "Renderiza diagramas Mermaid ou Graphviz e, quando o plano pede, "
            "uma ilustração conceitual por janela com o modelo de difusão."
        ),
        folder="06_illustration_gen",
    ),
    DepartmentSpec(
        id="slide_builder",
        title="Slides",
        description=(
            "Monta a apresentação clara com bullets curtos, figuras e notas, "
            "e converte o mesmo arquivo para PDF."
        ),
        folder="07_slide_builder",
    ),
    DepartmentSpec(
        id="audio_narrator",
        title="Narração",
        description=(
            "Prepara o resumo para fala e sintetiza o áudio no idioma "
            "escolhido, exportando audio_resumo.mp3."
        ),
        folder="08_audio_narrator",
    ),
    DepartmentSpec(
        id="cleanup_manager",
        title="Limpeza",
        description=(
            "Confere os quatro artefatos finais e apaga o vídeo original "
            "e os temporários pesados."
        ),
        folder="09_cleanup_manager",
    ),
)

DEPARTMENT_BY_ID = {item.id: item for item in DEPARTMENTS}
DEPARTMENT_ORDER = [item.id for item in DEPARTMENTS]


def partial_paths(department_id: str) -> tuple[str, ...]:
    """Caminhos relativos ao job que a etapa produz e que a retomada apaga."""
    mapping: dict[str, tuple[str, ...]] = {
        "media_extractor": ("temp/audio.wav", "temp/frames", "temp/media.json"),
        "audio_transcriber": ("temp/transcript.srt", "temp/transcript.json"),
        "slide_analyzer": ("temp/slides_analysis.json",),
        "content_organizer": (
            "temp/chunks",
            "temp/partials",
            "temp/deck.json",
            "temp/outline.md",
        ),
        "markdown_builder": ("output/resumo.md",),
        "illustration_gen": ("temp/illustrations",),
        "slide_builder": ("output/slides.pptx", "output/slides.pdf"),
        "audio_narrator": ("output/audio_resumo.mp3", "temp/narration"),
        "cleanup_manager": (),
    }
    return mapping[department_id]
