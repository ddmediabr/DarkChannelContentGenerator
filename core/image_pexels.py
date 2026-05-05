import os
from pathlib import Path

import requests
from PIL import Image


PEXELS_SEARCH_URL = "https://api.pexels.com/v1/search"
TARGET_SIZE = (1920, 1080)


def _api_key() -> str:
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY não configurada.")
    return key


def buscar_imagem(keywords: str, orientacao: str = "landscape", per_page: int = 5) -> dict | None:
    headers = {"Authorization": _api_key()}
    params = {
        "query": keywords,
        "orientation": orientacao,
        "per_page": per_page,
        "size": "large",
    }
    r = requests.get(PEXELS_SEARCH_URL, headers=headers, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    fotos = data.get("photos", [])
    return fotos[0] if fotos else None


def baixar_imagem(url: str, destino: Path) -> Path:
    r = requests.get(url, timeout=60, stream=True)
    r.raise_for_status()
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "wb") as f:
        for chunk in r.iter_content(8192):
            f.write(chunk)
    return destino


def normalizar_imagem(caminho: Path, tamanho: tuple[int, int] = TARGET_SIZE) -> Path:
    img = Image.open(caminho).convert("RGB")
    img_ratio = img.width / img.height
    target_ratio = tamanho[0] / tamanho[1]

    if img_ratio > target_ratio:
        nova_largura = int(img.height * target_ratio)
        offset = (img.width - nova_largura) // 2
        img = img.crop((offset, 0, offset + nova_largura, img.height))
    else:
        nova_altura = int(img.width / target_ratio)
        offset = (img.height - nova_altura) // 2
        img = img.crop((0, offset, img.width, offset + nova_altura))

    img = img.resize(tamanho, Image.LANCZOS)
    img.save(caminho, "JPEG", quality=90)
    return caminho


def obter_imagem_para_cena(
    keywords: str,
    pasta_destino: Path,
    nome_arquivo: str,
) -> Path | None:
    foto = buscar_imagem(keywords)
    if not foto:
        return None

    src = foto.get("src", {})
    url = src.get("large2x") or src.get("large") or src.get("original")
    if not url:
        return None

    destino = pasta_destino / f"{nome_arquivo}.jpg"
    baixar_imagem(url, destino)
    normalizar_imagem(destino)
    return destino
