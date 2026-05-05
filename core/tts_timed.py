import asyncio
import subprocess
from pathlib import Path

import edge_tts


async def _gerar_audio_cena_async(
    texto: str,
    voz: str,
    destino: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> None:
    communicate = edge_tts.Communicate(text=texto, voice=voz, rate=rate, pitch=pitch)
    await communicate.save(str(destino))


def _duracao_arquivo(caminho: Path) -> float:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(caminho),
            ],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return float(result.stdout.strip())
    except (FileNotFoundError, subprocess.TimeoutExpired, ValueError):
        pass
    return _duracao_via_mutagen(caminho)


def _duracao_via_mutagen(caminho: Path) -> float:
    try:
        from mutagen.mp3 import MP3
        return float(MP3(str(caminho)).info.length)
    except Exception:
        return _duracao_via_pydub(caminho)


def _duracao_via_pydub(caminho: Path) -> float:
    try:
        from pydub.utils import mediainfo
        info = mediainfo(str(caminho))
        return float(info.get("duration", 0) or 0)
    except Exception:
        from moviepy.editor import AudioFileClip
        with AudioFileClip(str(caminho)) as clip:
            return float(clip.duration)


def gerar_audios_por_cena(
    cenas: list,
    voz: str,
    pasta_destino: Path,
    rate: str = "+0%",
    pitch: str = "+0Hz",
) -> None:
    pasta_destino.mkdir(parents=True, exist_ok=True)

    async def _runner():
        for cena in cenas:
            destino = pasta_destino / f"scene_{cena.ordem:03d}.mp3"
            await _gerar_audio_cena_async(cena.narration, voz, destino, rate=rate, pitch=pitch)
            cena.audio_path = str(destino)

    asyncio.run(_runner())

    for cena in cenas:
        if cena.audio_path:
            cena.duracao_s = _duracao_arquivo(Path(cena.audio_path))
