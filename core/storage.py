from datetime import datetime
from pathlib import Path

from slugify import slugify


OUTPUTS_DIR = Path(__file__).resolve().parent.parent / "outputs"


def criar_pasta_projeto(titulo: str) -> Path:
    data = datetime.now().strftime("%Y-%m-%d")
    slug = slugify(titulo or "sem-titulo")[:60] or "sem-titulo"
    hora = datetime.now().strftime("%H%M%S")
    pasta = OUTPUTS_DIR / data / f"{hora}_{slug}"
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def salvar_roteiro_md(
    pasta: Path,
    titulo: str,
    story_angle: str,
    facts_and_data: str,
    script: str,
    tema: str,
) -> Path:
    md = (
        f"# {titulo}\n\n"
        f"**Tema:** {tema}\n\n"
        f"## Story Angle\n\n{story_angle}\n\n"
        f"## Facts and Data\n\n{facts_and_data}\n\n"
        f"## Script\n\n{script}\n"
    )
    arquivo = pasta / "roteiro.md"
    arquivo.write_text(md, encoding="utf-8")
    return arquivo


def salvar_script_puro(pasta: Path, script: str) -> Path:
    arquivo = pasta / "script.txt"
    arquivo.write_text(script, encoding="utf-8")
    return arquivo


def salvar_raw(pasta: Path, raw: str) -> Path:
    arquivo = pasta / "resposta_bruta.txt"
    arquivo.write_text(raw, encoding="utf-8")
    return arquivo
