import os
from pathlib import Path

import google.generativeai as genai
import pandas as pd

from . import niches_storage


PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "ideation.txt"


def _resumir_transcricao(texto: str, max_chars: int = 3000) -> str:
    if len(texto) <= max_chars:
        return texto
    metade = max_chars // 2
    return texto[:metade] + "\n[...corte...]\n" + texto[-metade:]


def _montar_tabela_videos(df: pd.DataFrame, top_n: int) -> str:
    cols = [
        "video_id", "titulo", "canal", "publicado_em", "duracao_min",
        "views", "likes", "views_por_dia", "score_viral",
    ]
    cols_existentes = [c for c in cols if c in df.columns]
    return df[cols_existentes].head(top_n).to_markdown(index=False)


def _montar_transcricoes_resumo(nicho: str, df: pd.DataFrame, n_topo: int) -> str:
    blocos = []
    for _, row in df.head(n_topo).iterrows():
        vid = row["video_id"]
        texto = niches_storage.carregar_transcricao(nicho, vid)
        if not texto:
            continue
        resumo = _resumir_transcricao(texto)
        blocos.append(
            f"### {row['titulo']} (id: {vid}, score: {row['score_viral']})\n\n{resumo}\n"
        )
    if not blocos:
        return "(nenhuma transcrição disponível — gere ideias apenas a partir dos títulos e métricas)"
    return "\n---\n".join(blocos)


def gerar_ideias(
    nicho: str,
    df_pesquisa: pd.DataFrame,
    n_ideias: int = 5,
    n_videos_planilha: int = 20,
    n_transcricoes_topo: int = 5,
    idioma: str = "Português (Brasil)",
    api_key: str | None = None,
    model_name: str | None = None,
) -> str:
    if df_pesquisa.empty:
        raise RuntimeError("Planilha de pesquisa está vazia. Rode a pesquisa primeiro.")

    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada.")
    model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    template = PROMPT_PATH.read_text(encoding="utf-8")
    prompt = template.format(
        nicho=nicho,
        n_ideias=n_ideias,
        n_videos=min(n_videos_planilha, len(df_pesquisa)),
        n_transcricoes_topo=n_transcricoes_topo,
        idioma=idioma,
        tabela_videos=_montar_tabela_videos(df_pesquisa, n_videos_planilha),
        transcricoes_resumo=_montar_transcricoes_resumo(nicho, df_pesquisa, n_transcricoes_topo),
    )

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(prompt)
    return response.text or ""
