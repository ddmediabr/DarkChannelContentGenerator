from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import (
    image_hf,
    image_pexels,
    metadata,
    scene_planner,
    tts_timed,
    video_builder,
)


@dataclass
class ProgressUpdate:
    etapa: str
    detalhe: str = ""
    pct: float = 0.0


ProgressFn = Callable[[ProgressUpdate], None]


def _noop_progress(_: ProgressUpdate) -> None:
    pass


def _carregar_roteiro(pasta_projeto: Path) -> tuple[str, str]:
    script_path = pasta_projeto / "script.txt"
    md_path = pasta_projeto / "roteiro.md"
    if not script_path.exists():
        raise FileNotFoundError(f"script.txt não encontrado em {pasta_projeto}")
    script = script_path.read_text(encoding="utf-8")

    titulo = pasta_projeto.name
    if md_path.exists():
        primeira = md_path.read_text(encoding="utf-8").splitlines()[0]
        if primeira.startswith("# "):
            titulo = primeira[2:].strip()
    return script, titulo


def montar_video_completo(
    pasta_projeto: Path,
    voz: str,
    n_cenas_alvo: int = 30,
    pct_ia: int = 20,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    idioma: str = "Português (Brasil)",
    api_key_gemini: str | None = None,
    model_name: str | None = None,
    progresso: ProgressFn | None = None,
) -> dict:
    progresso = progresso or _noop_progress
    pasta_projeto = Path(pasta_projeto)
    pasta_imagens = pasta_projeto / "images"
    pasta_audios = pasta_projeto / "scene_audio"
    pasta_imagens.mkdir(exist_ok=True)
    pasta_audios.mkdir(exist_ok=True)

    progresso(ProgressUpdate("planejando_cenas", "lendo roteiro", 0.05))
    roteiro, titulo = _carregar_roteiro(pasta_projeto)

    progresso(ProgressUpdate("planejando_cenas", "Gemini decompondo roteiro em cenas", 0.10))
    cenas = scene_planner.planejar_cenas(
        roteiro=roteiro,
        n_cenas_alvo=n_cenas_alvo,
        pct_ia=pct_ia,
        api_key=api_key_gemini,
        model_name=model_name,
    )
    scene_planner.salvar_cenas(pasta_projeto, cenas)
    progresso(ProgressUpdate("planejando_cenas", f"{len(cenas)} cenas planejadas", 0.15))

    total = len(cenas)
    for i, cena in enumerate(cenas, 1):
        nome = f"{cena.ordem:03d}_{cena.tipo}"
        try:
            if cena.tipo == "key_moment" and cena.ai_prompt:
                progresso(ProgressUpdate("imagens", f"[{i}/{total}] IA: {cena.ai_prompt[:60]}", 0.15 + 0.30 * (i / total)))
                path = image_hf.gerar_imagem_para_cena(cena.ai_prompt, pasta_imagens, nome)
            else:
                kw = cena.pexels_keywords or " ".join(cena.narration.split()[:5])
                progresso(ProgressUpdate("imagens", f"[{i}/{total}] Pexels: {kw}", 0.15 + 0.30 * (i / total)))
                path = image_pexels.obter_imagem_para_cena(kw, pasta_imagens, nome)

            if not path and cena.tipo == "key_moment":
                kw = cena.pexels_keywords or " ".join(cena.narration.split()[:5])
                path = image_pexels.obter_imagem_para_cena(kw, pasta_imagens, nome)
            if not path and cena.tipo == "broll" and cena.ai_prompt:
                path = image_hf.gerar_imagem_para_cena(cena.ai_prompt, pasta_imagens, nome)

            if path:
                cena.image_path = str(path)
        except Exception as e:
            progresso(ProgressUpdate("imagens", f"[{i}/{total}] erro: {e}", 0.15 + 0.30 * (i / total)))

    cenas_validas = [c for c in cenas if c.image_path]
    if not cenas_validas:
        raise RuntimeError("Nenhuma imagem foi gerada/baixada. Verifique as chaves do Pexels e Hugging Face.")

    progresso(ProgressUpdate("audio", "gerando narração por cena", 0.55))
    tts_timed.gerar_audios_por_cena(cenas_validas, voz=voz, pasta_destino=pasta_audios, rate=rate, pitch=pitch)

    progresso(ProgressUpdate("audio", "concatenando áudio final", 0.70))
    audio_final = pasta_projeto / "audio.mp3"
    video_builder.concatenar_audios_cenas(cenas_validas, audio_final)

    scene_planner.salvar_cenas(pasta_projeto, cenas)

    progresso(ProgressUpdate("video", "montando MP4", 0.75))
    video_path = pasta_projeto / "video.mp4"
    video_builder.montar_video(cenas_validas, audio_final, video_path)

    progresso(ProgressUpdate("metadados", "gerando título/descrição/tags", 0.95))
    meta = metadata.gerar_metadados(
        roteiro=roteiro,
        titulo_original=titulo,
        idioma=idioma,
        api_key=api_key_gemini,
        model_name=model_name,
    )
    arquivos_meta = metadata.salvar_metadados(pasta_projeto, meta)

    progresso(ProgressUpdate("concluido", "tudo pronto", 1.0))

    return {
        "video": video_path,
        "audio": audio_final,
        "cenas": len(cenas_validas),
        "metadados": arquivos_meta,
        "titulo_final": meta.titulo_principal,
    }
