"""Gera uma imagem com SDXL-Turbo e confirma a descarga da VRAM."""

from __future__ import annotations

import gc
import subprocess
from pathlib import Path


def memory() -> str:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader"],
        check=False,
        capture_output=True,
        text=True,
    )
    return (result.stdout or result.stderr).strip()


def main() -> None:
    import torch
    from diffusers import AutoPipelineForText2Image

    print("VRAM antes", memory(), flush=True)
    pipe = AutoPipelineForText2Image.from_pretrained(
        "stabilityai/sdxl-turbo",
        torch_dtype=torch.float16,
        variant="fp16",
    )
    pipe.enable_attention_slicing()
    pipe.to("cuda")
    print("VRAM com o modelo", memory(), flush=True)
    image = pipe(
        prompt="Simple educational illustration of a chalkboard diagram, clean background, no text, no watermark",
        num_inference_steps=1,
        guidance_scale=0.0,
        height=512,
        width=512,
    ).images[0]
    destination = Path("/data/sdxl-turbo.png")
    image.save(destination)
    print("IMAGEM", destination, destination.stat().st_size, flush=True)
    del pipe
    gc.collect()
    torch.cuda.empty_cache()
    print("VRAM depois", memory(), flush=True)


if __name__ == "__main__":
    main()
