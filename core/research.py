import os
import re
from datetime import datetime, timedelta, timezone

import pandas as pd
from googleapiclient.discovery import build


ISO_DURATION_RE = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")


def _build_client(api_key: str | None = None):
    api_key = api_key or os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        raise RuntimeError("YOUTUBE_API_KEY não configurada no .env")
    return build("youtube", "v3", developerKey=api_key, cache_discovery=False)


def _iso_to_seconds(iso: str) -> int:
    if not iso:
        return 0
    m = ISO_DURATION_RE.match(iso)
    if not m:
        return 0
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + s


def _published_after(dias: int) -> str:
    dt = datetime.now(timezone.utc) - timedelta(days=dias)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _calcular_score(views: int, dias_desde_publicacao: float, likes: int) -> float:
    if dias_desde_publicacao < 1:
        dias_desde_publicacao = 1
    views_por_dia = views / dias_desde_publicacao
    engajamento = (likes / views) if views > 0 else 0
    return round(views_por_dia * (1 + engajamento * 10), 2)


def buscar_videos(
    query: str,
    dias: int = 90,
    max_resultados: int = 50,
    idioma: str = "pt",
    region_code: str = "BR",
    duracao_minima_min: int = 4,
    api_key: str | None = None,
) -> pd.DataFrame:
    youtube = _build_client(api_key)

    search_response = youtube.search().list(
        q=query,
        part="id,snippet",
        type="video",
        maxResults=min(max_resultados, 50),
        order="viewCount",
        publishedAfter=_published_after(dias),
        relevanceLanguage=idioma,
        regionCode=region_code,
    ).execute()

    video_ids = [item["id"]["videoId"] for item in search_response.get("items", []) if item["id"].get("videoId")]
    if not video_ids:
        return pd.DataFrame()

    videos_response = youtube.videos().list(
        part="snippet,statistics,contentDetails",
        id=",".join(video_ids),
    ).execute()

    rows = []
    agora = datetime.now(timezone.utc)
    for item in videos_response.get("items", []):
        snippet = item["snippet"]
        stats = item.get("statistics", {})
        details = item.get("contentDetails", {})

        duracao_s = _iso_to_seconds(details.get("duration", ""))
        if duracao_s < duracao_minima_min * 60:
            continue

        publicado = datetime.fromisoformat(snippet["publishedAt"].replace("Z", "+00:00"))
        dias_desde = (agora - publicado).total_seconds() / 86400

        views = int(stats.get("viewCount", 0))
        likes = int(stats.get("likeCount", 0))
        comments = int(stats.get("commentCount", 0))
        score = _calcular_score(views, dias_desde, likes)

        rows.append({
            "video_id": item["id"],
            "titulo": snippet["title"],
            "canal": snippet["channelTitle"],
            "channel_id": snippet["channelId"],
            "publicado_em": publicado.strftime("%Y-%m-%d"),
            "dias_publicado": round(dias_desde, 1),
            "duracao_min": round(duracao_s / 60, 1),
            "views": views,
            "likes": likes,
            "comentarios": comments,
            "views_por_dia": round(views / max(dias_desde, 1), 0),
            "score_viral": score,
            "url": f"https://www.youtube.com/watch?v={item['id']}",
            "descricao": snippet.get("description", "")[:500],
        })

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values("score_viral", ascending=False).reset_index(drop=True)


def top_canais(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return df
    agregado = (
        df.groupby(["canal", "channel_id"])
        .agg(
            videos=("video_id", "count"),
            views_totais=("views", "sum"),
            score_medio=("score_viral", "mean"),
        )
        .reset_index()
        .sort_values("score_medio", ascending=False)
        .head(n)
    )
    agregado["views_totais"] = agregado["views_totais"].astype(int)
    agregado["score_medio"] = agregado["score_medio"].round(2)
    return agregado
