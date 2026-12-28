# Automação Completa: Gemini → Google Sheets → GitHub Actions

Agora a sua fila de pautas fica no **Google Sheets**:
- **Sua planilha:** https://docs.google.com/spreadsheets/d/1X8BqXayljzrCgx9LhniM_SG9L6GpKgsDwfe_zKbITzY/edit
- **Aba `Fila`:** `ID`, `Data_Prevista`, `Ticker`, `Empresa`, `Status` (`pendente` / `gerado` / `publicado`), `Legenda_Post`, `JSON_Pauta` e `Observacoes`.
- **Aba `Resumo`:** contagem automática por status.

## Rotina semanal (sem precisar abrir o GitHub)
1. Uma vez por semana, entre no chat do Gemini e peça as sugestões de pauta para os próximos 7 dias.
2. Aprove (ou troque alguma) e peça para atualizar sua planilha **Fila de Vídeos - Investimentos (GitHub Actions)**.
3. Todo dia às **08h00 (horário de Brasília)**, o GitHub Actions lê a próxima linha `pendente`, gera o MP4 com narração e legenda do Whisper, envia no seu **Telegram** (junto com a legenda pronta para postar!) e salva em *Artifacts*.

## Configuração inicial no GitHub (uma única vez)
1. Crie um repositório no GitHub (ex.: `videos-investimentos`) e suba todos os arquivos deste `.zip` (incluindo `.github/workflows/diario.yml`).
2. Em **Settings → Secrets and variables → Actions → New repository secret**, adicione:
   - `GOOGLE_SHEET_ID` = `1X8BqXayljzrCgx9LhniM_SG9L6GpKgsDwfe_zKbITzY`
   - *(Recomendado para marcar `gerado` automaticamente na planilha)* `GOOGLE_SERVICE_ACCOUNT_JSON` = JSON da Service Account do Google Cloud (com a planilha compartilhada com o e-mail dessa conta como **Editor**).
   - *(Opcional para receber no celular)* `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID`.
3. Se você não configurar `GOOGLE_SERVICE_ACCOUNT_JSON`, deixe a planilha como **"Qualquer pessoa com o link pode ver"** para leitura via CSV (ou use o fallback local `pautas.json`).
4. Clique na aba **Actions → Gerar vídeo diário de investimentos → Run workflow** para testar na hora!
