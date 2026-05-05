import json
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

import google.generativeai as genai


PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "scene_planner.txt"


@dataclass
class Cena:
    ordem: int
    tipo: str
    narration: str
    pexels_keywords: str | None = None
    ai_prompt: str | None = None
    image_path: str | None = None
    audio_path: str | None = None
    duracao_s: float = 0.0


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text


def _planejar_cenas_raw(
    roteiro: str,
    n_cenas_alvo: int,
    pct_ia: int,
    api_key: str | None,
    model_name: str | None,
) -> str:
    api_key = api_key or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY não configurada.")
    model_name = model_name or os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    template = PROMPT_PATH.read_text(encoding="utf-8")
    prompt = template.format(
        roteiro=roteiro,
        n_cenas_alvo=n_cenas_alvo,
        pct_ia=pct_ia,
    )

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(prompt)
    return response.text or ""


def planejar_cenas(
    roteiro: str,
    n_cenas_alvo: int = 30,
    pct_ia: int = 20,
    api_key: str | None = None,
    model_name: str | None = None,
) -> list[Cena]:
    raw = _planejar_cenas_raw(roteiro, n_cenas_alvo, pct_ia, api_key, model_name)
    raw_clean = _strip_code_fences(raw)

    try:
        data = json.loads(raw_clean)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Gemini não retornou JSON válido. Erro: {e}\n\nResposta:\n{raw[:1000]}")

    cenas_raw = data.get("cenas", [])
    cenas: list[Cena] = []
    for c in cenas_raw:
        cenas.append(Cena(
            ordem=int(c.get("ordem", len(cenas) + 1)),
            tipo=c.get("tipo", "broll"),
            narration=(c.get("narration") or "").strip(),
            pexels_keywords=c.get("pexels_keywords"),
            ai_prompt=c.get("ai_prompt"),
        ))

    cenas = [c for c in cenas if c.narration]
    cenas.sort(key=lambda x: x.ordem)
    for i, c in enumerate(cenas, 1):
        c.ordem = i
    return cenas


def cenas_para_dict(cenas: list[Cena]) -> list[dict]:
    return [asdict(c) for c in cenas]


def cenas_de_dict(items: list[dict]) -> list[Cena]:
    return [Cena(**item) for item in items]


def salvar_cenas(pasta: Path, cenas: list[Cena]) -> Path:
    arquivo = pasta / "cenas.json"
    arquivo.write_text(
        json.dumps(cenas_para_dict(cenas), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return arquivo


def carregar_cenas(pasta: Path) -> list[Cena]:
    arquivo = pasta / "cenas.json"
    data = json.loads(arquivo.read_text(encoding="utf-8"))
    return cenas_de_dict(data)
