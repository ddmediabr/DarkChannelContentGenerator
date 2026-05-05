from datetime import datetime
from pathlib import Path

import pandas as pd
from slugify import slugify


DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "niches"


def pasta_nicho(nicho: str) -> Path:
    slug = slugify(nicho) or "sem-nicho"
    pasta = DATA_DIR / slug
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "transcripts").mkdir(exist_ok=True)
    return pasta


def listar_nichos() -> list[str]:
    if not DATA_DIR.exists():
        return []
    return sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())


def salvar_pesquisa(nicho: str, df: pd.DataFrame) -> Path:
    pasta = pasta_nicho(nicho)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    arquivo = pasta / f"research_{timestamp}.csv"
    df.to_csv(arquivo, index=False, encoding="utf-8-sig")
    return arquivo


def listar_pesquisas(nicho: str) -> list[Path]:
    pasta = pasta_nicho(nicho)
    return sorted(pasta.glob("research_*.csv"), reverse=True)


def carregar_pesquisa(arquivo: Path) -> pd.DataFrame:
    return pd.read_csv(arquivo)


def caminho_transcricao(nicho: str, video_id: str) -> Path:
    return pasta_nicho(nicho) / "transcripts" / f"{video_id}.txt"


def salvar_transcricao(nicho: str, video_id: str, texto: str) -> Path:
    arquivo = caminho_transcricao(nicho, video_id)
    arquivo.write_text(texto, encoding="utf-8")
    return arquivo


def carregar_transcricao(nicho: str, video_id: str) -> str | None:
    arquivo = caminho_transcricao(nicho, video_id)
    if arquivo.exists():
        return arquivo.read_text(encoding="utf-8")
    return None


def salvar_ideias(nicho: str, conteudo_md: str) -> Path:
    pasta = pasta_nicho(nicho)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    arquivo = pasta / f"ideas_{timestamp}.md"
    arquivo.write_text(conteudo_md, encoding="utf-8")
    return arquivo


def listar_ideias(nicho: str) -> list[Path]:
    pasta = pasta_nicho(nicho)
    return sorted(pasta.glob("ideas_*.md"), reverse=True)
