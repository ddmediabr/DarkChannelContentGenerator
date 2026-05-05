import os
import re
from dataclasses import dataclass
from pathlib import Path

import google.generativeai as genai


PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "dark_channel.txt"


@dataclass
class GeneratedScript:
    titulo: str
    story_angle: str
    facts_and_data: str
    script: str
    raw: str


def _load_prompt_template() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def _build_prompt(
    tema: str,
    idioma: str,
    duracao_minutos: int,
    story_angle_input: str,
    facts_input: str,
    transcricoes: str,
) -> str:
    palavras_alvo = duracao_minutos * 150
    template = _load_prompt_template()
    return template.format(
        tema=tema.strip(),
        idioma=idioma,
        duracao_minutos=duracao_minutos,
        palavras_alvo=palavras_alvo,
        story_angle_input=story_angle_input.strip() or "(deixar a IA decidir)",
        facts_input=facts_input.strip() or "(deixar a IA pesquisar e propor)",
        transcricoes=transcricoes.strip() or "(nenhuma referência fornecida)",
    )


def _extract_section(raw: str, marker: str, next_markers: list[str]) -> str:
    pattern = rf"==={marker}===\s*(.*?)(?=" + "|".join(rf"==={m}===" for m in next_markers) + ")"
    match = re.search(pattern, raw, re.DOTALL)
    return match.group(1).strip() if match else ""


def _parse_response(raw: str) -> GeneratedScript:
    titulo = _extract_section(raw, "TITULO", ["STORY_ANGLE", "FACTS_AND_DATA", "SCRIPT", "FIM"])
    story_angle = _extract_section(raw, "STORY_ANGLE", ["FACTS_AND_DATA", "SCRIPT", "FIM"])
    facts = _extract_section(raw, "FACTS_AND_DATA", ["SCRIPT", "FIM"])
    script = _extract_section(raw, "SCRIPT", ["FIM"])

    return GeneratedScript(
        titulo=titulo,
        story_angle=story_angle,
        facts_and_data=facts,
        script=script,
        raw=raw,
    )


def generate_script(
    tema: str,
    idioma: str = "Português (Brasil)",
    duracao_minutos: int = 8,
    story_angle_input: str = "",
    facts_input: str = "",
    transcricoes: str = "",
    api_key: str | None = None,
    model_name: str | None = None,
) -> GeneratedScript:
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada. Crie um .env a partir de .env.example.")

    model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)

    prompt = _build_prompt(
        tema=tema,
        idioma=idioma,
        duracao_minutos=duracao_minutos,
        story_angle_input=story_angle_input,
        facts_input=facts_input,
        transcricoes=transcricoes,
    )

    response = model.generate_content(prompt)
    raw = response.text or ""
    return _parse_response(raw)
