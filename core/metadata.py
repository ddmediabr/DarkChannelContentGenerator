import os
import re
from dataclasses import dataclass
from pathlib import Path

import google.generativeai as genai


PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "metadata.txt"


@dataclass
class Metadados:
    titulo_principal: str
    titulos_alternativos: str
    descricao: str
    tags: str
    raw: str


def _extract(raw: str, marker: str, next_markers: list[str]) -> str:
    pattern = rf"==={marker}===\s*(.*?)(?=" + "|".join(rf"==={m}===" for m in next_markers) + ")"
    m = re.search(pattern, raw, re.DOTALL)
    return m.group(1).strip() if m else ""


def gerar_metadados(
    roteiro: str,
    titulo_original: str,
    idioma: str = "Português (Brasil)",
    api_key: str | None = None,
    model_name: str | None = None,
) -> Metadados:
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada.")
    model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    template = PROMPT_PATH.read_text(encoding="utf-8")
    prompt = template.format(roteiro=roteiro, titulo_original=titulo_original, idioma=idioma)

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)
    raw = (model.generate_content(prompt).text or "").strip()

    return Metadados(
        titulo_principal=_extract(raw, "TITULO_PRINCIPAL", ["TITULOS_ALTERNATIVOS", "DESCRICAO", "TAGS", "FIM"]),
        titulos_alternativos=_extract(raw, "TITULOS_ALTERNATIVOS", ["DESCRICAO", "TAGS", "FIM"]),
        descricao=_extract(raw, "DESCRICAO", ["TAGS", "FIM"]),
        tags=_extract(raw, "TAGS", ["FIM"]),
        raw=raw,
    )


def salvar_metadados(pasta: Path, meta: Metadados) -> dict[str, Path]:
    arquivos = {
        "titulo": pasta / "titulo_final.txt",
        "descricao": pasta / "descricao.txt",
        "tags": pasta / "tags.txt",
        "raw": pasta / "metadata_bruta.txt",
    }
    conteudo = (
        f"PRINCIPAL:\n{meta.titulo_principal}\n\n"
        f"ALTERNATIVOS:\n{meta.titulos_alternativos}\n"
    )
    arquivos["titulo"].write_text(conteudo, encoding="utf-8")
    arquivos["descricao"].write_text(meta.descricao, encoding="utf-8")
    arquivos["tags"].write_text(meta.tags, encoding="utf-8")
    arquivos["raw"].write_text(meta.raw, encoding="utf-8")
    return arquivos
