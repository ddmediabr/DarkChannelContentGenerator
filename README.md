# Dark Channel — Pipeline de Conteúdo QUANDO INSTALAR RODE ISSO:

git clone https://github.com/ddmediabr/DarkChannelContentGenerator.git
cd DarkChannelContentGenerator
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py

Painel local em Streamlit que automatiza o pipeline de produção de vídeos para "Canais Dark":

```
🔥 Pesquisa  →  📊 Referências  →  💡 Ideias  →  ✍️ Roteiro  →  🎬 Vídeo + Metadados
```

Inspirado na metodologia do canal Tenote (4 agentes: Pesquisa, Extração, Ideação, Execução).

## Stack

- **Python + Streamlit** — interface web local
- **YouTube Data API v3** — descoberta de tendências
- **youtube-transcript-api** — extração das legendas dos vídeos
- **Gemini API** — ideação validada por dados + geração de roteiro + decomposição em cenas + metadados
- **Edge-TTS** — narração (gratuita, ilimitada, vozes pt-BR)
- **Pexels API** — banco de imagens grátis para B-roll
- **Hugging Face Inference API** — geração de imagens IA para cenas-chave (SDXL)
- **moviepy + Pillow + ffmpeg** — montagem do MP4 1920x1080 com efeito Ken Burns

## Setup

1. **Python 3.10+** instalado.

2. **Crie o venv e instale as deps:**

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Crie as API keys (todas gratuitas, sem cartão):**

   **a) Gemini** — https://aistudio.google.com/app/apikey
   **b) YouTube Data API v3** — https://console.cloud.google.com/apis/credentials (lembre de Enable a "YouTube Data API v3" em "Library")
   **c) Pexels** — https://www.pexels.com/api/ (200 req/h grátis)
   **d) Hugging Face** — https://huggingface.co/settings/tokens (token "Read" basta)

4. **Copie `.env.example` para `.env`** e cole as chaves:

   ```
   GEMINI_API_KEY=...
   GEMINI_MODEL=gemini-2.0-flash
   YOUTUBE_API_KEY=...
   PEXELS_API_KEY=...
   HF_API_KEY=...
   HF_IMAGE_MODEL=stabilityai/stable-diffusion-xl-base-1.0
   ```

5. **Rode:**

   ```powershell
   streamlit run app.py
   ```

## Fluxo de uso

### 1. 🔥 Pesquisa
Você informa um nicho (ex: "guerras esquecidas") e o agente:
- Busca os vídeos mais relevantes via YouTube Data API
- Calcula um **score de viralidade** (`views_por_dia × engajamento`)
- Salva tudo em `data/niches/<nicho>/research_<data>.csv`

### 2. 📊 Referências
Seleciona uma pesquisa salva e baixa as **transcrições automáticas** dos top vídeos (legendas que o YouTube já gera). Salva em `data/niches/<nicho>/transcripts/<video_id>.txt`.

### 3. 💡 Ideias
O Gemini lê a planilha + transcrições e propõe **ideias originais validadas por dados reais**, com:
- Padrões observados nos números
- Story angle único pra cada ideia
- Justificativa citando métricas da planilha
- Vídeos de referência (IDs)

Salva em `data/niches/<nicho>/ideas_<data>.md`. Você escolhe uma ideia e clica em **➡️ Enviar para aba Roteiro**.

### 4. ✍️ Roteiro & Áudio
Gera o roteiro completo (Título, Story Angle, Facts, Script narrado) + áudio MP3. Salva em `outputs/<data>/<hora>_<slug>/`.

### 5. 🎬 Vídeo
Pega um roteiro existente e:
1. **Decompõe** o roteiro em ~30 cenas (Gemini classifica cada uma como `key_moment` IA ou `broll` Pexels)
2. **Gera/baixa** as imagens (SDXL via HF para cenas-chave, Pexels para B-roll)
3. **Gera narração** por cena com Edge-TTS (mede duração de cada uma)
4. **Concatena áudio** + monta MP4 1920x1080 com efeito **Ken Burns** (zoom suave)
5. **Gera metadados** (título principal + 2 alternativos, descrição com hashtags, 15-20 tags)

Saídas finais em `outputs/<data>/<slug>/`:

```
roteiro.md, script.txt, audio.mp3
cenas.json
images/001_broll.jpg, 002_key_moment.jpg, ...
scene_audio/scene_001.mp3, ...
video.mp4              ← VÍDEO PRONTO PRA POSTAR
titulo_final.txt, descricao.txt, tags.txt
```

> **Tempo típico:** 3–8 min para vídeo de 8 min (depende do nº de cenas IA — SDXL leva ~15s/img).

## Estrutura

```
.
├── app.py                          # UI Streamlit (4 abas)
├── core/
│   ├── research.py                 # Agente 1 — YouTube Data API
│   ├── extraction.py               # Agente 2 — transcrições
│   ├── ideation.py                 # Agente 3 — ideias validadas
│   ├── script_generator.py         # Agente 4 — roteiro (Gemini)
│   ├── tts.py                      # Edge-TTS
│   ├── storage.py                  # gravação dos roteiros finais
│   └── niches_storage.py           # gravação por nicho
├── prompts/
│   ├── dark_channel.txt            # prompt do roteirista
│   └── ideation.txt                # prompt da ideação
├── data/niches/                    # planilhas + transcrições + ideias (gerado)
├── outputs/                        # roteiros + áudios finais (gerado)
├── requirements.txt
└── .env.example
```

## Roadmap

- [x] Geração de roteiro + áudio
- [x] Agente de pesquisa (YouTube API)
- [x] Agente de extração (transcrições)
- [x] Agente de ideação validada por dados
- [x] Montagem do vídeo final (cenas IA + Pexels + Ken Burns + metadados)
- [ ] Thumbnail automática
- [ ] Música de fundo + legendas queimadas
- [ ] Voz premium ElevenLabs
- [ ] Upload automático YouTube (OAuth2)
- [ ] Dashboard de canais próprios

## Troubleshooting

- **`YOUTUBE_API_KEY não configurada`** → confira `.env` ou cole na barra lateral.
- **Quota exceeded (Gemini)** → crie a key em um projeto NOVO no AI Studio.
- **Quota exceeded (YouTube)** → 10k unidades/dia. 1 busca custa ~100 unidades. Espere 24h ou use outra key.
- **Sem transcrição disponível** → muitos vídeos não têm legenda automática habilitada. O agente pula e segue.
- **Resposta sem `===SCRIPT===`** → rode novamente, o Gemini ocasionalmente ignora o formato.
