import asyncio
from pathlib import Path

import edge_tts


VOZES_PT_BR = {
    "Antônio (masculino, sério)": "pt-BR-AntonioNeural",
    "Francisca (feminino, dinâmica)": "pt-BR-FranciscaNeural",
    "Thalita (feminino, jovem)": "pt-BR-ThalitaNeural",
}

VOZES_EN_US = {
    "Guy (masculino, narrador)": "en-US-GuyNeural",
    "Aria (feminino, dinâmica)": "en-US-AriaNeural",
    "Davis (masculino, grave)": "en-US-DavisNeural",
}


def listar_vozes(idioma: str) -> dict[str, str]:
    if idioma.lower().startswith("port"):
        return VOZES_PT_BR
    if idioma.lower().startswith(("ing", "eng")):
        return VOZES_EN_US
    return {**VOZES_PT_BR, **VOZES_EN_US}


async def _gerar_audio_async(
    texto: str,
    voz: str,
    output_path: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> None:
    communicate = edge_tts.Communicate(text=texto, voice=voz, rate=rate, pitch=pitch)
    await communicate.save(str(output_path))


def gerar_audio(
    texto: str,
    voz: str,
    output_path: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    asyncio.run(_gerar_audio_async(texto, voz, output_path, rate=rate, pitch=pitch))
    return output_path
