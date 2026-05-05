import os
import time
from pathlib import Path

import requests
from PIL import Image

from .image_pexels import normalizar_imagem


HF_INFERENCE_URL = "https://api-inference.huggingface.co/models/{model}"

NEGATIVE_PROMPT = (
    "text, letters, words, writing, watermark, signature, caption, subtitle, "
    "logo, label, signs, lowres, blurry, distorted, deformed, ugly, "
    "bad anatomy, extra fingers, mutation"
)


def _api_key() -> str:
    key = os.getenv("HF_API_KEY")
    if not key:
        raise RuntimeError("HF_API_KEY não configurada.")
    return key


def _model() -> str:
    return os.getenv("HF_IMAGE_MODEL", "stabilityai/stable-diffusion-xl-base-1.0")


def gerar_imagem(
    prompt: str,
    destino: Path,
    width: int = 1024,
    height: int = 576,
    max_retries: int = 3,
    wait_on_loading: int = 20,
) -> Path | None:
    url = HF_INFERENCE_URL.format(model=_model())
    headers = {
        "Authorization": f"Bearer {_api_key()}",
        "Accept": "image/png",
    }
    payload = {
        "inputs": prompt,
        "parameters": {
            "negative_prompt": NEGATIVE_PROMPT,
            "width": width,
            "height": height,
            "num_inference_steps": 30,
            "guidance_scale": 7.5,
        },
        "options": {"wait_for_model": True},
    }

    for tentativa in range(1, max_retries + 1):
        try:
            r = requests.post(url, headers=headers, json=payload, timeout=180)
        except requests.RequestException:
            if tentativa == max_retries:
                return None
            time.sleep(wait_on_loading)
            continue

        if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/"):
            destino.parent.mkdir(parents=True, exist_ok=True)
            with open(destino, "wb") as f:
                f.write(r.content)
            try:
                Image.open(destino).verify()
            except Exception:
                return None
            normalizar_imagem(destino, tamanho=(1920, 1080))
            return destino

        if r.status_code in (503, 429):
            time.sleep(wait_on_loading)
            continue

        if r.status_code == 503:
            time.sleep(wait_on_loading)
            continue

        return None

    return None


def gerar_imagem_para_cena(
    prompt: str,
    pasta_destino: Path,
    nome_arquivo: str,
) -> Path | None:
    destino = pasta_destino / f"{nome_arquivo}.jpg"
    return gerar_imagem(prompt, destino)
