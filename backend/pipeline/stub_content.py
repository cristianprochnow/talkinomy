"""Material fictício usado quando PIPELINE_MODE=stub."""

from __future__ import annotations

from pipeline.deck import DeckFile, SlideSpec


def sample_outline(language: str, filename: str) -> str:
    if language == "en-us":
        return f"""# Study notes: {filename}

Local simulation of the study material. A real run replaces this text with the lecture synthesis.

## The idea in one page

The lecture separates the problem, the mechanism, and a worked example. Keep the definition next to the example so the note can be reread without the video.

## What to remember

- Name the concept before listing the steps.
- Keep one concrete example with its numbers or inputs.
- Record the limit of the idea: when it stops applying.

## Worked example

A short input goes through the same steps the instructor used. The result is checked against the definition, not only against the final number.

## Review

Reread the definition, cover the example, and try to reconstruct the steps aloud.
"""
    return f"""# Resumo de estudo: {filename}

Simulação local do material. Uma execução real substitui este texto pela síntese da aula.

## A ideia em uma página

A aula separa o problema, o mecanismo e um exemplo resolvido. A definição fica ao lado do exemplo para o material ser relido sem o vídeo.

## O que guardar

- Nomear o conceito antes de listar os passos.
- Conservar um exemplo concreto, com os dados usados na aula.
- Registrar o limite da ideia: quando ela deixa de valer.

## Exemplo

Um caso curto percorre os mesmos passos do professor. O resultado é conferido com a definição, não só com o número final.

## Revisão

Reler a definição, cobrir o exemplo e tentar reconstruir os passos em voz alta.
"""


def sample_deck(language: str, filename: str) -> DeckFile:
    if language == "en-us":
        return DeckFile(
            title=f"Study notes: {filename}",
            slides=[
                SlideSpec(
                    title="The idea in one page",
                    section="Overview",
                    bullets=[
                        "Separate the problem, the mechanism, and the example.",
                        "Keep the definition beside the worked case.",
                        "The note must stand without the video.",
                    ],
                    speaker_notes="Open by saying what the student should be able to redo.",
                    visual="none",
                ),
                SlideSpec(
                    title="How the pieces connect",
                    section="Mechanism",
                    bullets=[
                        "Start from the input named in class.",
                        "Follow one transformation at a time.",
                        "Stop when the definition is satisfied.",
                    ],
                    speaker_notes="Walk the diagram from left to right.",
                    visual="mermaid",
                    visual_source="flowchart LR\n  A[Input] --> B[Step]\n  B --> C[Result]",
                ),
                SlideSpec(
                    title="A limit worth remembering",
                    section="Concept",
                    bullets=[
                        "The idea applies inside the conditions from class.",
                        "Outside those conditions, use another tool.",
                    ],
                    speaker_notes="Give the counterexample the instructor used.",
                    visual="conceptual",
                    visual_source="A simple classroom blackboard with a clear diagram and no written words",
                ),
                SlideSpec(
                    title="Review",
                    section="Close",
                    bullets=[
                        "Restate the definition.",
                        "Rebuild the example from memory.",
                        "Name the limit of the idea.",
                    ],
                    speaker_notes="Close with the three review prompts.",
                    visual="graphviz",
                    visual_source="digraph G { rankdir=LR; definition -> example -> limit }",
                ),
            ],
        )
    return DeckFile(
        title=f"Resumo de estudo: {filename}",
        slides=[
            SlideSpec(
                title="A ideia em uma página",
                section="Visão geral",
                bullets=[
                    "Separar problema, mecanismo e exemplo.",
                    "Deixar a definição ao lado do caso resolvido.",
                    "O material precisa valer sem o vídeo.",
                ],
                speaker_notes="Abra dizendo o que a pessoa deve conseguir refazer.",
                visual="none",
            ),
            SlideSpec(
                title="Como as peças se ligam",
                section="Mecanismo",
                bullets=[
                    "Partir do dado citado na aula.",
                    "Seguir uma transformação de cada vez.",
                    "Parar quando a definição estiver satisfeita.",
                ],
                speaker_notes="Percorra o diagrama da esquerda para a direita.",
                visual="mermaid",
                visual_source="flowchart LR\n  A[Entrada] --> B[Passo]\n  B --> C[Resultado]",
            ),
            SlideSpec(
                title="Um limite para lembrar",
                section="Conceito",
                bullets=[
                    "A ideia vale nas condições dadas em aula.",
                    "Fora delas, outro instrumento entra no lugar.",
                ],
                speaker_notes="Conte o contraexemplo usado pelo professor.",
                visual="conceptual",
                visual_source="Ilustração didática simples de um quadro com um diagrama claro, sem texto escrito",
            ),
            SlideSpec(
                title="Revisão",
                section="Fecho",
                bullets=[
                    "Reescrever a definição.",
                    "Reconstruir o exemplo de memória.",
                    "Nomear o limite da ideia.",
                ],
                speaker_notes="Feche com as três perguntas de revisão.",
                visual="graphviz",
                visual_source="digraph G { rankdir=LR; definicao -> exemplo -> limite }",
            ),
        ],
    )
