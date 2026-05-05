from dataclasses import dataclass

from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

from . import niches_storage


@dataclass
class ResultadoExtracao:
    video_id: str
    sucesso: bool
    motivo: str = ""
    caracteres: int = 0


def extrair_transcricao(video_id: str, idiomas: list[str] | None = None) -> str | None:
    idiomas = idiomas or ["pt", "pt-BR", "en"]
    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=idiomas)
    except (TranscriptsDisabled, NoTranscriptFound, VideoUnavailable):
        return None
    except Exception:
        return None

    snippets = getattr(fetched, "snippets", None) or []
    return " ".join((s.text or "").replace("\n", " ").strip() for s in snippets if getattr(s, "text", None))


def extrair_lote(
    nicho: str,
    video_ids: list[str],
    idiomas: list[str] | None = None,
    forcar: bool = False,
) -> list[ResultadoExtracao]:
    resultados: list[ResultadoExtracao] = []
    for vid in video_ids:
        if not forcar:
            existente = niches_storage.carregar_transcricao(nicho, vid)
            if existente:
                resultados.append(ResultadoExtracao(vid, True, "já existia", len(existente)))
                continue

        texto = extrair_transcricao(vid, idiomas)
        if texto is None:
            resultados.append(ResultadoExtracao(vid, False, "sem legenda disponível"))
            continue

        niches_storage.salvar_transcricao(nicho, vid, texto)
        resultados.append(ResultadoExtracao(vid, True, "extraída", len(texto)))

    return resultados
