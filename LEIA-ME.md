# Kit de Vídeos Animados de Investimentos (1080×1920)

Este kit gera vídeos verticais animados no estilo **Reels / TikTok / YouTube Shorts** com narração e legendas automáticas usando **HyperFrames + Whisper + FFmpeg**.

## 1. O que instalar no seu PC (uma única vez)

Funciona em **Windows, macOS ou Linux**:

1. **Node.js 22+**: baixe em [nodejs.org](https://nodejs.org/) e instale.
2. **HyperFrames**: no terminal, rode:
   ```bash
   npm install -g hyperframes
   ```
3. **FFmpeg**:
   - Windows: `winget install Gyan.FFmpeg`
   - macOS: `brew install ffmpeg`
   - Linux (Ubuntu/Debian): `sudo apt install ffmpeg`
4. **Python 3.10+** + bibliotecas do kit:
   ```bash
   pip install -r requirements.txt
   ```
   *(Isso instala o **Whisper** e o **edge-tts**, que gera voz em português do Brasil gratuitamente e sem precisar de chave de API.)*

## 2. Como gerar um vídeo novo

1. Copie `exemplos/CXSE3.json` para um novo arquivo (ex.: `exemplos/BBSE3.json`).
2. Troque os números, textos e as 6 frases de `narracao`.
3. Rode no terminal:
   ```bash
   python gerar_video.py exemplos/BBSE3.json
   ```
4. Em poucos minutos, o vídeo pronto com áudio e legendas estará na pasta `saida/BBSE3_final.mp4`!

Dicas úteis:
- Teste só o HTML rapidamente (sem renderizar vídeo):
  ```bash
  python gerar_video.py exemplos/CXSE3.json --dry-run
  ```
- Renderize sem áudio:
  ```bash
  python gerar_video.py exemplos/CXSE3.json --sem-audio
  ```

## 3. Como automatizar 1 vídeo por dia

1. Crie uma pasta/fila de arquivos `.json` (ou uma planilha no Google Sheets).
2. Configure um agendamento diário:
   - No seu PC: **Agendador de Tarefas** (Windows) ou `cron` (Mac/Linux).
   - Na nuvem (para rodar com PC desligado): **VPS barata** com `n8n` ou `cron`.
3. Após gerar `saida/<TICKER>_final.mp4`, conecte o envio às APIs oficiais (**YouTube Data API v3**, **Instagram Graph API** e **TikTok Content Posting API**) ou a um agendador como **Postiz**.

> **Aviso importante:** mantenha sempre o aviso de conteúdo educativo (não é recomendação de investimento) e confira os números antes de publicar.
