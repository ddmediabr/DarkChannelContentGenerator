from pathlib import Path

import numpy as np
from PIL import Image


def _try_import_moviepy():
    try:
        from moviepy.editor import (
            AudioFileClip,
            ImageClip,
            concatenate_videoclips,
            concatenate_audioclips,
        )
        return AudioFileClip, ImageClip, concatenate_videoclips, concatenate_audioclips
    except ImportError:
        from moviepy import (
            AudioFileClip,
            ImageClip,
            concatenate_videoclips,
            concatenate_audioclips,
        )
        return AudioFileClip, ImageClip, concatenate_videoclips, concatenate_audioclips


def _ken_burns(image_path: str, duracao: float, alvo: tuple[int, int], zoom_inicial: float = 1.0, zoom_final: float = 1.08):
    AudioFileClip, ImageClip, _, _ = _try_import_moviepy()

    img = Image.open(image_path).convert("RGB")
    if img.size != alvo:
        img = img.resize(alvo, Image.LANCZOS)

    base = np.array(img)
    h, w = base.shape[:2]

    def make_frame(t: float):
        progresso = min(max(t / max(duracao, 0.01), 0), 1)
        zoom = zoom_inicial + (zoom_final - zoom_inicial) * progresso

        crop_w = int(w / zoom)
        crop_h = int(h / zoom)
        x = (w - crop_w) // 2
        y = (h - crop_h) // 2
        recorte = base[y:y + crop_h, x:x + crop_w]

        pil = Image.fromarray(recorte).resize((w, h), Image.LANCZOS)
        return np.array(pil)

    try:
        from moviepy.editor import VideoClip
    except ImportError:
        from moviepy import VideoClip

    clip = VideoClip(make_frame, duration=duracao)
    clip.size = alvo
    return clip


def montar_video(
    cenas: list,
    audio_completo: Path,
    saida: Path,
    fps: int = 30,
    resolucao: tuple[int, int] = (1920, 1080),
) -> Path:
    AudioFileClip, ImageClip, concatenate_videoclips, _ = _try_import_moviepy()

    clips = []
    for cena in cenas:
        if not cena.image_path or not cena.duracao_s:
            continue
        clip = _ken_burns(cena.image_path, cena.duracao_s, resolucao)
        clips.append(clip)

    if not clips:
        raise RuntimeError("Nenhuma cena com imagem + duração para montar.")

    video = concatenate_videoclips(clips, method="chain")
    audio = AudioFileClip(str(audio_completo))

    if hasattr(video, "with_audio"):
        video = video.with_audio(audio)
    else:
        video = video.set_audio(audio)

    saida.parent.mkdir(parents=True, exist_ok=True)
    video.write_videofile(
        str(saida),
        fps=fps,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        preset="medium",
        bitrate="5000k",
    )
    video.close()
    audio.close()
    return saida


def concatenar_audios_cenas(cenas: list, saida: Path) -> Path:
    AudioFileClip, _, _, concatenate_audioclips = _try_import_moviepy()
    audios = [AudioFileClip(c.audio_path) for c in cenas if c.audio_path]
    if not audios:
        raise RuntimeError("Nenhum áudio de cena disponível.")
    final = concatenate_audioclips(audios)
    saida.parent.mkdir(parents=True, exist_ok=True)
    final.write_audiofile(str(saida), codec="aac" if saida.suffix == ".m4a" else "libmp3lame", logger=None)
    final.close()
    for a in audios:
        a.close()
    return saida
