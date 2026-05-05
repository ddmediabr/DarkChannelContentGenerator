import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from core import extraction, ideation, niches_storage, pipeline, research
from core.script_generator import generate_script
from core.storage import (
    criar_pasta_projeto,
    salvar_raw,
    salvar_roteiro_md,
    salvar_script_puro,
)
from core.tts import gerar_audio, listar_vozes


OUTPUTS_DIR = Path(__file__).resolve().parent / "outputs"


load_dotenv()

st.set_page_config(page_title="Dark Channel — Pipeline", page_icon="🎙️", layout="wide")

st.title("🎙️ Dark Channel — Pipeline de Conteúdo")
st.caption("Pesquisa → Extração → Ideação → Roteiro & Áudio")

# ─────────────────────────────────── Sidebar
with st.sidebar:
    st.header("⚙️ Configuração")
    gemini_key = st.text_input(
        "Gemini API Key",
        value=os.getenv("GEMINI_API_KEY", ""),
        type="password",
        help="https://aistudio.google.com/app/apikey",
    )
    youtube_key = st.text_input(
        "YouTube Data API Key",
        value=os.getenv("YOUTUBE_API_KEY", ""),
        type="password",
        help="https://console.cloud.google.com/apis/credentials",
    )
    pexels_key = st.text_input(
        "Pexels API Key",
        value=os.getenv("PEXELS_API_KEY", ""),
        type="password",
        help="https://www.pexels.com/api/",
    )
    hf_key = st.text_input(
        "Hugging Face API Key",
        value=os.getenv("HF_API_KEY", ""),
        type="password",
        help="https://huggingface.co/settings/tokens",
    )
    hf_model = st.text_input(
        "Modelo HF (imagens)",
        value=os.getenv("HF_IMAGE_MODEL", "stabilityai/stable-diffusion-xl-base-1.0"),
    )
    model_name = st.text_input(
        "Modelo Gemini",
        value=os.getenv("GEMINI_MODEL", "gemini-2.0-flash"),
    )
    if gemini_key:
        os.environ["GEMINI_API_KEY"] = gemini_key
    if youtube_key:
        os.environ["YOUTUBE_API_KEY"] = youtube_key
    if pexels_key:
        os.environ["PEXELS_API_KEY"] = pexels_key
    if hf_key:
        os.environ["HF_API_KEY"] = hf_key
    if hf_model:
        os.environ["HF_IMAGE_MODEL"] = hf_model
    if model_name:
        os.environ["GEMINI_MODEL"] = model_name

    st.divider()
    st.markdown("**Fluxo:**\n1. Pesquisa → 2. Referências → 3. Ideias → 4. Roteiro → 5. Vídeo")


# Estado compartilhado entre abas
ss = st.session_state
ss.setdefault("df_pesquisa", pd.DataFrame())
ss.setdefault("nicho_atual", "")
ss.setdefault("ideias_md", "")


tab_pesq, tab_ref, tab_idea, tab_script, tab_video = st.tabs([
    "🔥 Pesquisa", "📊 Referências", "💡 Ideias", "✍️ Roteiro", "🎬 Vídeo",
])


# ─────────────────────────────────── Aba 1: Pesquisa
with tab_pesq:
    st.subheader("Agente 1 — Pesquisa de Tendências")
    st.caption("Busca vídeos virais no YouTube por nicho e calcula score de viralidade.")

    col1, col2 = st.columns([2, 1])
    with col1:
        nicho = st.text_input(
            "Nicho / palavra-chave de busca*",
            value=ss.nicho_atual,
            placeholder="Ex.: guerras esquecidas, mistérios não resolvidos, vilões da história",
        )
    with col2:
        idioma_busca = st.selectbox("Idioma", ["pt", "en", "es"], index=0)
        regiao = st.selectbox("Região", ["BR", "US", "PT", "ES"], index=0)

    col3, col4, col5, col6 = st.columns(4)
    with col3:
        dias = st.number_input("Janela (dias)", 7, 365, 90)
    with col4:
        max_resultados = st.number_input("Máx. resultados", 10, 50, 50)
    with col5:
        duracao_min = st.number_input("Duração mín. (min)", 0, 60, 4)
    with col6:
        st.write("")
        st.write("")
        buscar = st.button("🔎 Buscar", type="primary", use_container_width=True)

    if buscar:
        if not nicho.strip():
            st.error("Informe um nicho.")
        elif not youtube_key:
            st.error("Informe a YouTube Data API Key na barra lateral.")
        else:
            try:
                with st.spinner("Buscando vídeos no YouTube..."):
                    df = research.buscar_videos(
                        query=nicho,
                        dias=dias,
                        max_resultados=max_resultados,
                        idioma=idioma_busca,
                        region_code=regiao,
                        duracao_minima_min=duracao_min,
                        api_key=youtube_key,
                    )
                if df.empty:
                    st.warning("Nenhum vídeo encontrado com esses critérios.")
                else:
                    arquivo = niches_storage.salvar_pesquisa(nicho, df)
                    ss.df_pesquisa = df
                    ss.nicho_atual = nicho
                    st.success(f"{len(df)} vídeos encontrados. Salvo em: `{arquivo.name}`")
            except Exception as e:
                st.error(f"Erro: {e}")
                st.exception(e)

    if not ss.df_pesquisa.empty:
        st.markdown("### Resultados (ordenados por score viral)")
        st.dataframe(
            ss.df_pesquisa[["titulo", "canal", "views", "views_por_dia", "score_viral", "duracao_min", "publicado_em", "url"]],
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("### Top canais do nicho")
        st.dataframe(research.top_canais(ss.df_pesquisa, n=10), use_container_width=True, hide_index=True)


# ─────────────────────────────────── Aba 2: Referências (Extração)
with tab_ref:
    st.subheader("Agente 2 — Extração de Transcrições")
    st.caption("Baixa as legendas dos vídeos selecionados para servirem de referência na ideação.")

    nichos_disponiveis = niches_storage.listar_nichos()
    if not nichos_disponiveis:
        st.info("Rode uma pesquisa primeiro na aba 🔥 Pesquisa.")
    else:
        nicho_sel = st.selectbox(
            "Nicho",
            nichos_disponiveis,
            index=nichos_disponiveis.index(ss.nicho_atual) if ss.nicho_atual in nichos_disponiveis else 0,
            key="nicho_ref",
        )

        pesquisas = niches_storage.listar_pesquisas(nicho_sel)
        if not pesquisas:
            st.info("Nenhuma pesquisa salva para esse nicho.")
        else:
            arquivo_sel = st.selectbox(
                "Pesquisa",
                pesquisas,
                format_func=lambda p: p.name,
            )
            df_carregado = niches_storage.carregar_pesquisa(arquivo_sel)
            st.dataframe(
                df_carregado[["titulo", "canal", "views_por_dia", "score_viral", "url"]],
                use_container_width=True,
                hide_index=True,
            )

            col_a, col_b = st.columns(2)
            with col_a:
                top_n_extrair = st.number_input("Extrair transcrições dos top N", 1, len(df_carregado), min(10, len(df_carregado)))
            with col_b:
                st.write("")
                st.write("")
                extrair = st.button("📥 Extrair transcrições", type="primary", use_container_width=True)

            if extrair:
                ids = df_carregado.head(top_n_extrair)["video_id"].tolist()
                progress = st.progress(0.0)
                resultados = []
                for i, vid in enumerate(ids, 1):
                    res = extraction.extrair_lote(nicho_sel, [vid])[0]
                    resultados.append(res)
                    progress.progress(i / len(ids))
                ok = sum(1 for r in resultados if r.sucesso)
                st.success(f"{ok}/{len(resultados)} transcrições extraídas.")
                with st.expander("Detalhes"):
                    for r in resultados:
                        ic = "✅" if r.sucesso else "❌"
                        st.write(f"{ic} `{r.video_id}` — {r.motivo} ({r.caracteres} chars)")

            st.markdown("### Transcrições já salvas para esse nicho")
            pasta = niches_storage.pasta_nicho(nicho_sel)
            transcripts = sorted((pasta / "transcripts").glob("*.txt"))
            if transcripts:
                st.write(f"{len(transcripts)} arquivos em `{pasta / 'transcripts'}`")
                for t in transcripts[:5]:
                    with st.expander(f"{t.stem}"):
                        st.text(t.read_text(encoding="utf-8")[:2000] + "...")
            else:
                st.caption("Nenhuma transcrição extraída ainda.")


# ─────────────────────────────────── Aba 3: Ideias
with tab_idea:
    st.subheader("Agente 3 — Ideação Validada por Dados")
    st.caption("O Gemini analisa a planilha + transcrições e propõe ideias com justificativa baseada em métricas reais.")

    nichos = niches_storage.listar_nichos()
    if not nichos:
        st.info("Rode uma pesquisa primeiro.")
    else:
        nicho_idea = st.selectbox(
            "Nicho",
            nichos,
            index=nichos.index(ss.nicho_atual) if ss.nicho_atual in nichos else 0,
            key="nicho_idea",
        )
        pesquisas = niches_storage.listar_pesquisas(nicho_idea)
        if not pesquisas:
            st.info("Nenhuma pesquisa salva.")
        else:
            arquivo_idea = st.selectbox("Pesquisa", pesquisas, format_func=lambda p: p.name, key="arq_idea")
            df_idea = niches_storage.carregar_pesquisa(arquivo_idea)

            col1, col2, col3 = st.columns(3)
            with col1:
                n_ideias = st.number_input("Quantidade de ideias", 1, 15, 5)
            with col2:
                n_videos_tab = st.number_input("Vídeos da planilha (top N)", 5, 50, 20)
            with col3:
                n_transcr = st.number_input("Transcrições (top N)", 0, 20, 5)

            idioma_idea = st.selectbox("Idioma das ideias", ["Português (Brasil)", "Inglês (EUA)"], key="idioma_idea")

            if st.button("💡 Gerar ideias", type="primary", use_container_width=True):
                if not gemini_key:
                    st.error("Informe a Gemini API Key na barra lateral.")
                else:
                    try:
                        with st.spinner("Gerando ideias..."):
                            md = ideation.gerar_ideias(
                                nicho=nicho_idea,
                                df_pesquisa=df_idea,
                                n_ideias=n_ideias,
                                n_videos_planilha=n_videos_tab,
                                n_transcricoes_topo=n_transcr,
                                idioma=idioma_idea,
                                api_key=gemini_key,
                                model_name=model_name,
                            )
                        arquivo_md = niches_storage.salvar_ideias(nicho_idea, md)
                        ss.ideias_md = md
                        st.success(f"Ideias salvas em: `{arquivo_md.name}`")
                    except Exception as e:
                        st.error(f"Erro: {e}")
                        st.exception(e)

            ideias_existentes = niches_storage.listar_ideias(nicho_idea)
            if ideias_existentes:
                arquivo_existente = st.selectbox(
                    "Carregar ideias salvas",
                    ideias_existentes,
                    format_func=lambda p: p.name,
                    key="ideias_carregadas",
                )
                if st.button("📂 Carregar"):
                    ss.ideias_md = arquivo_existente.read_text(encoding="utf-8")

            if ss.ideias_md:
                st.markdown(ss.ideias_md)
                st.divider()
                st.markdown("### Mandar uma ideia para o roteiro")
                tema_escolhido = st.text_input(
                    "Título da ideia escolhida",
                    placeholder="Cole o título da ideia que você quer roteirizar",
                    key="tema_escolhido_input",
                )
                angle_escolhido = st.text_area(
                    "Story angle (cole da ideia escolhida)",
                    height=80,
                    key="angle_escolhido_input",
                )
                if st.button("➡️ Enviar para aba Roteiro"):
                    if not tema_escolhido.strip():
                        st.error("Cole o título da ideia antes de enviar.")
                    else:
                        ss["tema_input"] = tema_escolhido
                        ss["story_angle_input"] = angle_escolhido
                        pasta = niches_storage.pasta_nicho(nicho_idea)
                        transcripts_dir = pasta / "transcripts"
                        if transcripts_dir.exists():
                            textos = []
                            for t in sorted(transcripts_dir.glob("*.txt"))[:5]:
                                textos.append(f"--- {t.stem} ---\n{t.read_text(encoding='utf-8')[:3000]}")
                            ss["transcricoes_input"] = "\n\n".join(textos)
                        ss["facts_input_field"] = ss.get("facts_input_field", "")
                        st.success("Ideia enviada. Abra a aba ✍️ Roteiro.")


# ─────────────────────────────────── Aba 4: Roteiro
with tab_script:
    st.subheader("Agente 4 — Geração de Roteiro & Áudio")

    col_in, col_out = st.columns([1, 1])

    with col_in:
        st.markdown("#### 📥 Entrada")
        tema = st.text_input("Tema do vídeo*", key="tema_input")
        idioma = st.selectbox("Idioma", ["Português (Brasil)", "Inglês (EUA)"], key="idioma_script")
        duracao = st.slider("Duração-alvo (min)", 3, 20, 8)

        with st.expander("Ângulo / fatos / referências", expanded=bool(ss.get("tema_input", ""))):
            story_angle_input = st.text_area("Story Angle", height=80, key="story_angle_input")
            facts_input = st.text_area("Facts/dados", height=100, key="facts_input_field")
            transcricoes = st.text_area(
                "Transcrições de referência",
                height=180,
                key="transcricoes_input",
            )

        st.markdown("#### 🎤 Voz")
        vozes = listar_vozes(idioma)
        voz_label = st.selectbox("Locutor", list(vozes.keys()))
        rate = st.select_slider("Velocidade", ["-20%", "-10%", "+0%", "+10%", "+20%"], value="+0%")
        pitch = st.select_slider("Tom", ["-10Hz", "-5Hz", "+0Hz", "+5Hz", "+10Hz"], value="+0Hz")
        gerar_audio_flag = st.checkbox("Gerar áudio (TTS)", value=True)
        botao = st.button("🚀 Gerar roteiro", type="primary", use_container_width=True)

    with col_out:
        st.markdown("#### 📤 Resultado")
        if botao:
            if not tema.strip():
                st.error("Informe um tema.")
                st.stop()
            if not gemini_key:
                st.error("Informe a Gemini API Key.")
                st.stop()
            try:
                with st.spinner("Gerando roteiro..."):
                    resultado = generate_script(
                        tema=tema,
                        idioma=idioma,
                        duracao_minutos=duracao,
                        story_angle_input=story_angle_input,
                        facts_input=facts_input,
                        transcricoes=transcricoes,
                        api_key=gemini_key,
                        model_name=model_name,
                    )
                if not resultado.script.strip():
                    st.warning("Resposta sem ===SCRIPT===. Veja a saída bruta abaixo.")
                    st.code(resultado.raw)
                    st.stop()

                pasta = criar_pasta_projeto(resultado.titulo or tema)
                md_path = salvar_roteiro_md(
                    pasta=pasta,
                    titulo=resultado.titulo or tema,
                    story_angle=resultado.story_angle,
                    facts_and_data=resultado.facts_and_data,
                    script=resultado.script,
                    tema=tema,
                )
                txt_path = salvar_script_puro(pasta, resultado.script)
                salvar_raw(pasta, resultado.raw)

                st.success(f"Salvo em: `{pasta}`")
                st.markdown(f"### 📌 {resultado.titulo}")
                with st.expander("Story Angle", expanded=True):
                    st.write(resultado.story_angle)
                with st.expander("Facts and Data"):
                    st.write(resultado.facts_and_data)
                with st.expander("Script (narração)", expanded=True):
                    st.write(resultado.script)

                with open(md_path, "rb") as f:
                    st.download_button("⬇️ Baixar roteiro.md", f, file_name="roteiro.md")
                with open(txt_path, "rb") as f:
                    st.download_button("⬇️ Baixar script.txt", f, file_name="script.txt")

                if gerar_audio_flag:
                    with st.spinner(f"Gerando áudio com {voz_label}..."):
                        audio_path = pasta / "audio.mp3"
                        gerar_audio(
                            texto=resultado.script,
                            voz=vozes[voz_label],
                            output_path=audio_path,
                            rate=rate,
                            pitch=pitch,
                        )
                    st.success(f"Áudio: `{audio_path}`")
                    st.audio(str(audio_path))
                    with open(audio_path, "rb") as f:
                        st.download_button("⬇️ Baixar audio.mp3", f, file_name="audio.mp3")

            except Exception as e:
                st.error(f"Erro: {e}")
                st.exception(e)
        else:
            st.info("Preencha o tema e clique em **Gerar roteiro**. Você pode preencher manualmente ou vir da aba 💡 Ideias.")


# ─────────────────────────────────── Aba 5: Vídeo
def _listar_projetos_outputs() -> list[Path]:
    if not OUTPUTS_DIR.exists():
        return []
    projetos = []
    for dia in OUTPUTS_DIR.iterdir():
        if not dia.is_dir():
            continue
        for proj in dia.iterdir():
            if proj.is_dir() and (proj / "script.txt").exists():
                projetos.append(proj)
    return sorted(projetos, key=lambda p: p.stat().st_mtime, reverse=True)


with tab_video:
    st.subheader("Agente 5 — Montagem de Vídeo")
    st.caption("Decompõe o roteiro em cenas, gera/baixa imagens (HF + Pexels), monta MP4 1920x1080 com Ken Burns, gera metadados.")

    projetos = _listar_projetos_outputs()
    if not projetos:
        st.info("Nenhum roteiro encontrado em `outputs/`. Gere um roteiro primeiro na aba ✍️ Roteiro.")
    else:
        proj_sel = st.selectbox(
            "Projeto (roteiro existente)",
            projetos,
            format_func=lambda p: f"{p.parent.name} / {p.name}",
        )

        col_a, col_b, col_c = st.columns(3)
        with col_a:
            n_cenas_alvo = st.number_input("Cenas-alvo", 10, 80, 30)
        with col_b:
            pct_ia = st.slider("% cenas IA (HF)", 0, 100, 20, 5)
        with col_c:
            idioma_vid = st.selectbox("Idioma metadados", ["Português (Brasil)", "Inglês (EUA)"], key="idioma_video")

        col_d, col_e, col_f = st.columns(3)
        with col_d:
            vozes_vid = listar_vozes(idioma_vid)
            voz_vid_label = st.selectbox("Locutor", list(vozes_vid.keys()), key="voz_video")
        with col_e:
            rate_vid = st.select_slider("Velocidade", ["-20%", "-10%", "+0%", "+10%", "+20%"], value="+0%", key="rate_video")
        with col_f:
            pitch_vid = st.select_slider("Tom", ["-10Hz", "-5Hz", "+0Hz", "+5Hz", "+10Hz"], value="+0Hz", key="pitch_video")

        st.warning(
            "⚠️ Esse processo é demorado: ~3–8 minutos dependendo do número de cenas IA. "
            "Verifique se PEXELS_API_KEY e HF_API_KEY estão configuradas na barra lateral."
        )

        if st.button("🎬 Montar vídeo completo", type="primary", use_container_width=True):
            faltando = []
            if not gemini_key:
                faltando.append("Gemini")
            if not pexels_key:
                faltando.append("Pexels")
            if not hf_key:
                faltando.append("Hugging Face")
            if faltando:
                st.error(f"Configure as chaves: {', '.join(faltando)}")
            else:
                progress_bar = st.progress(0.0)
                status_box = st.empty()

                def _on_progress(update):
                    progress_bar.progress(min(max(update.pct, 0.0), 1.0))
                    status_box.info(f"**{update.etapa}** — {update.detalhe}")

                try:
                    resultado = pipeline.montar_video_completo(
                        pasta_projeto=proj_sel,
                        voz=vozes_vid[voz_vid_label],
                        n_cenas_alvo=n_cenas_alvo,
                        pct_ia=pct_ia,
                        rate=rate_vid,
                        pitch=pitch_vid,
                        idioma=idioma_vid,
                        api_key_gemini=gemini_key,
                        model_name=model_name,
                        progresso=_on_progress,
                    )
                    st.success(f"🎉 Vídeo pronto: `{resultado['video']}`")
                    st.video(str(resultado["video"]))
                    st.markdown(f"**Título sugerido:** {resultado['titulo_final']}")
                    st.markdown(f"**Cenas geradas:** {resultado['cenas']}")

                    cols = st.columns(4)
                    with open(resultado["video"], "rb") as f:
                        cols[0].download_button("⬇️ video.mp4", f, file_name="video.mp4")
                    with open(resultado["metadados"]["titulo"], "rb") as f:
                        cols[1].download_button("⬇️ titulo.txt", f, file_name="titulo_final.txt")
                    with open(resultado["metadados"]["descricao"], "rb") as f:
                        cols[2].download_button("⬇️ descricao.txt", f, file_name="descricao.txt")
                    with open(resultado["metadados"]["tags"], "rb") as f:
                        cols[3].download_button("⬇️ tags.txt", f, file_name="tags.txt")

                except Exception as e:
                    st.error(f"Erro: {e}")
                    st.exception(e)

        existing_video = proj_sel / "video.mp4"
        if existing_video.exists():
            st.divider()
            st.markdown("### Vídeo já existente neste projeto")
            st.video(str(existing_video))
