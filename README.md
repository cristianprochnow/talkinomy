# Talkinomy

Transforma uma videoaula longa em quatro materiais de estudo, no seu computador: resumo em Markdown, slides em PowerPoint, o mesmo deck em PDF e a narração em MP3. A fila, o progresso e os resultados ficam em arquivos Markdown. Não há banco de dados.

O processamento é estritamente um vídeo por vez e uma etapa por vez. Whisper, o modelo de visão, o modelo de texto e o gerador de imagens não ficam carregados juntos na RTX 3060.

## O que você precisa

Linux com Docker Engine, Compose v2 e a GPU já liberada para os containers. Este projeto não instala driver nem NVIDIA Container Toolkit.

Hardware de referência: Ryzen 5 5600, RTX 3060 12 GB, 32 GB de RAM. Os pesos (Whisper, Qwen 2.5 VL 7B, Qwen 2.5 14B, SDXL-Turbo e as vozes Piper) ocupam algumas dezenas de gigabytes no volume `ai_models_cache` e em `ollama_models`. O primeiro início baixa o que ainda não estiver em cache.

## Subir

Produção, com a interface em [http://localhost:8080](http://localhost:8080):

```bash
docker compose up --build
```

Desenvolvimento, com a API em [http://localhost:8000](http://localhost:8000) e o Vite em [http://localhost:5173](http://localhost:5173):

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build
```

Os padrões estão no `compose.yaml` e em `.env.example`. Copie o exemplo para `.env` só se quiser trocar modelo, voz, janela de síntese ou o modo da fila.

`PIPELINE_MODE=stub` percorre as nove etapas e gera materiais fictícios, sem GPU. Serve para a interface e para os testes. `PIPELINE_MODE=real` é o padrão e usa FFmpeg, faster-whisper, Ollama, Mermaid ou Graphviz, SDXL-Turbo, LibreOffice e Piper.

## Fila

O estado mora em `data/`, montado como `/workspace` nos containers:

```text
data/
├── queue.md
└── jobs/<id>/
    ├── PROGRESS.md
    ├── input/          # apagado ao concluir
    ├── temp/           # apagado ao concluir
    └── output/
        ├── resumo.md
        ├── slides.pptx
        ├── slides.pdf
        └── audio_resumo.mp3
```

Dá para remover um item que ainda está na fila ou que falhou. Um item em processamento ou concluído responde `409`. Um item que falhou pode voltar para a fila; as etapas já concluídas não são refeitas. Se o worker cair no meio, ele retoma a etapa interrompida.

## Testes sem GPU

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/pytest
```
