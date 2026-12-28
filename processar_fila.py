#!/usr/bin/env python3
"""
Seleciona o próximo ticker com Status='pendente' na sua planilha do Google Sheets
(ou em pautas.json como fallback local) e chama gerar_video.py.

Como conectar ao Google Sheets (no GitHub Actions Secrets):
  - GOOGLE_SHEET_ID = 1X8BqXayljzrCgx9LhniM_SG9L6GpKgsDwfe_zKbITzY
  - GOOGLE_SERVICE_ACCOUNT_JSON (opcional, mas recomendado): permite atualizar
    automaticamente a coluna Status de 'pendente' -> 'gerado' na planilha!
    Sem ele, a planilha precisa estar como 'Qualquer pessoa com o link pode ver'
    para leitura via CSV (e o status é controlado localmente).
"""

import csv
import io
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QUEUE_FILE = ROOT / "pautas.json"
GH_OUTPUT = os.environ.get("GITHUB_OUTPUT")
DEFAULT_SHEET_ID = "1X8BqXayljzrCgx9LhniM_SG9L6GpKgsDwfe_zKbITzY"


def write_output(key: str, val: str):
    if GH_OUTPUT:
        with open(GH_OUTPUT, "a", encoding="utf-8") as f:
            f.write(f"{key}={val}\n")


def fetch_from_sheet_gspread(sheet_id: str, sa_json: str, forced: str):
    import gspread
    from google.oauth2.service_account import Credentials

    creds = Credentials.from_service_account_info(
        json.loads(sa_json),
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    gc = gspread.authorize(creds)
    ws = gc.open_by_key(sheet_id).worksheet("Fila")
    records = ws.get_all_records()

    for idx, row in enumerate(records, start=2):
        ticker = str(row.get("Ticker", "")).strip().upper()
        status = str(row.get("Status", "")).strip().lower()
        match = (ticker == forced) if forced else (status == "pendente")
        if match and row.get("JSON_Pauta"):
            payload = json.loads(row["JSON_Pauta"])
            legenda = str(row.get("Legenda_Post", "")).strip()
            return ticker, payload, legenda, lambda: ws.update_cell(idx, 5, "gerado")
    return None, None, "", None


def fetch_from_sheet_csv(sheet_id: str, forced: str):
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Fila"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        text = resp.read().decode("utf-8")
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        ticker = str(row.get("Ticker", "")).strip().upper()
        status = str(row.get("Status", "")).strip().lower()
        match = (ticker == forced) if forced else (status == "pendente")
        if match and row.get("JSON_Pauta"):
            payload = json.loads(row["JSON_Pauta"])
            legenda = str(row.get("Legenda_Post", "")).strip()
            return ticker, payload, legenda, None
    return None, None, "", None


def main():
    forced = os.environ.get("INPUT_TICKER", "").strip().upper()
    sheet_id = os.environ.get("GOOGLE_SHEET_ID", DEFAULT_SHEET_ID).strip()
    sa_json = os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON", "").strip()

    ticker = None
    payload = None
    legenda = ""
    mark_done = None

    if sheet_id and sa_json:
        print(f"📊 Lendo planilha Google Sheets via Service Account ({sheet_id})...")
        ticker, payload, legenda, mark_done = fetch_from_sheet_gspread(sheet_id, sa_json, forced)
    elif sheet_id:
        print(f"📊 Tentando ler planilha Google Sheets via CSV ({sheet_id})...")
        try:
            ticker, payload, legenda, mark_done = fetch_from_sheet_csv(sheet_id, forced)
        except Exception as exc:
            print(f"⚠️ Não foi possível ler via CSV ({exc}). Usando pautas.json local.")

    if not payload and QUEUE_FILE.exists():
        queue = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
        for item in queue:
            t = item["ticker"].upper()
            match = (t == forced) if forced else (item.get("status") == "pendente")
            cand = ROOT / item["arquivo"]
            if match and cand.exists():
                ticker = t
                payload = json.loads(cand.read_text(encoding="utf-8"))
                def _mark_local(it=item, q=queue):
                    it["status"] = "gerado"
                    QUEUE_FILE.write_text(json.dumps(q, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                mark_done = _mark_local
                break

    if not payload:
        print("ℹ️ Nenhuma pauta pendente encontrada.")
        write_output("ticker", "")
        write_output("updated", "false")
        return

    tmp_json = ROOT / "pautas" / f"{ticker}.json"
    tmp_json.parent.mkdir(parents=True, exist_ok=True)
    tmp_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"🎯 Gerando vídeo para: {ticker}")
    subprocess.run([sys.executable, str(ROOT / "gerar_video.py"), str(tmp_json)], check=True)

    # Salva legenda pronta para postar se veio da planilha
    if legenda:
        out_dir = ROOT / "saida"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{ticker}_legenda.txt").write_text(legenda + "\n", encoding="utf-8")

    write_output("ticker", ticker)
    if mark_done:
        mark_done()
        write_output("updated", "true" if not sa_json else "false")
    else:
        write_output("updated", "false")


if __name__ == "__main__":
    main()
