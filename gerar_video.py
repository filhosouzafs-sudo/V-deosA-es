#!/usr/bin/env python3
"""
Gerador automático de vídeos verticais (1080x1920) sobre ações usando:
- HyperFrames (HTML/CSS/GSAP -> MP4)
- edge-tts (narração gratuita em português do Brasil)
- OpenAI Whisper (legendas sincronizadas automaticamente)
- FFmpeg (mixagem de áudio e legendas estilizadas no vídeo final)

Uso:
    python gerar_video.py exemplos/CXSE3.json
    python gerar_video.py exemplos/CXSE3.json --dry-run   # só gera o HTML para testar
"""

import argparse
import asyncio
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_HTML = BASE_DIR / "template" / "index.html"
BUILD_DIR = BASE_DIR / "build"
OUT_DIR = BASE_DIR / "saida"

# Janelas exatas de cada cena em segundos (total = 54s)
SCENE_WINDOWS = [
    (0.10, 7.80),
    (8.15, 16.75),
    (17.15, 25.75),
    (26.15, 34.75),
    (35.15, 43.75),
    (44.15, 53.75),
]

VOICE = "pt-BR-AntonioNeural"  # Alternativa feminina: pt-BR-FranciscaNeural


def run(cmd, cwd=None):
    print("→", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=cwd, check=True)


def build_svg_line_chart(precos):
    """Calcula o caminho SVG da linha de preços para 12 pontos mensais."""
    n = len(precos)
    p_min = min(precos)
    p_max = max(precos)
    pad = max((p_max - p_min) * 0.15, 0.5)
    y_lo = math.floor((p_min - pad) * 10) / 10
    y_hi = math.ceil((p_max + pad) * 10) / 10

    x0, x1 = 55, 850
    y_top, y_bot = 27, 295

    pts = []
    for i, p in enumerate(precos):
        x = x0 + (x1 - x0) * (i / max(n - 1, 1))
        ratio = (p - y_lo) / max(y_hi - y_lo, 0.01)
        y = y_bot - ratio * (y_bot - y_top)
        pts.append((round(x, 1), round(y, 1), p))

    line_d = "M " + " L ".join(f"{x} {y}" for x, y, _ in pts)
    area_d = f"{line_d} L {pts[-1][0]} 310 L {pts[0][0]} 310 Z"

    peak = max(pts, key=lambda t: t[2])
    start = pts[0]
    end = pts[-1]

    fmt_brl = lambda v: f"R$ {v:.2f}".replace(".", ",")
    return {
        "line_d": line_d,
        "area_d": area_d,
        "start_x": start[0], "start_y": start[1], "start_lbl": fmt_brl(start[2]),
        "peak_x": peak[0], "peak_y": peak[1], "peak_lbl": f"Pico: {fmt_brl(peak[2])}",
        "end_x": end[0], "end_y": end[1], "end_lbl": fmt_brl(end[2]),
        "peak_rect_x": round(max(40, min(700, peak[0] - 78)), 1),
    }


def render_html(data, out_html: Path):
    html = TEMPLATE_HTML.read_text(encoding="utf-8")

    # Lucro bars (height proportional to max value)
    bars = data["lucros_trimestrais"]
    max_lucro = max(b["valor_bi"] for b in bars) or 1.0
    bar_heights = [int(round(330 * (b["valor_bi"] / max_lucro))) for b in bars]

    # Donut offset (r=142 => circumference = 892.2)
    payout = float(data["dividendos"]["payout_pct"])
    donut_offset = round(892.2 * (1 - max(0, min(100, payout)) / 100), 1)

    # 52-week range position
    a = data["acao"]
    span = max(a["max_52s"] - a["min_52s"], 0.01)
    range_pct = round(max(0, min(100, (a["preco_atual"] - a["min_52s"]) / span * 100)), 1)

    chart = build_svg_line_chart(a["precos_mensais"])
    fmt_brl = lambda v: f"R$ {v:.2f}".replace(".", ",")

    replacements = {
        "{{TICKER}}": data["ticker"],
        "{{EMPRESA_NOME}}": data["empresa_nome"],
        "{{EMPRESA_TITULO_HTML}}": data["empresa_titulo_html"],
        "{{PERIODO_BADGE}}": data["periodo_badge"],
        "{{SUBTITULO_CAPA}}": data["subtitulo_capa"],
        "{{PILL_1}}": data["pills_capa"][0],
        "{{PILL_2}}": data["pills_capa"][1],
        "{{PILL_3}}": data["pills_capa"][2],
        "{{MODELO_SUBTITULO}}": data["modelo_subtitulo"],
        "{{SEG_1_TIT}}": data["segmentos"][0]["titulo"],
        "{{SEG_1_DESC}}": data["segmentos"][0]["descricao"],
        "{{SEG_1_MET}}": data["segmentos"][0]["metrica"],
        "{{SEG_2_TIT}}": data["segmentos"][1]["titulo"],
        "{{SEG_2_DESC}}": data["segmentos"][1]["descricao"],
        "{{SEG_2_MET}}": data["segmentos"][1]["metrica"],
        "{{SEG_3_TIT}}": data["segmentos"][2]["titulo"],
        "{{SEG_3_DESC}}": data["segmentos"][2]["descricao"],
        "{{SEG_3_MET}}": data["segmentos"][2]["metrica"],
        "{{SEG_4_TIT}}": data["segmentos"][3]["titulo"],
        "{{SEG_4_DESC}}": data["segmentos"][3]["descricao"],
        "{{SEG_4_MET}}": data["segmentos"][3]["metrica"],
        "{{BANNER_MODELO}}": data["banner_modelo"],
        "{{Q1_VAL}}": bars[0]["texto"], "{{Q1_CRESC}}": bars[0]["crescimento"],
        "{{Q1_LBL}}": bars[0]["label"], "{{Q1_H}}": str(bar_heights[0]),
        "{{Q2_VAL}}": bars[1]["texto"], "{{Q2_CRESC}}": bars[1]["crescimento"],
        "{{Q2_LBL}}": bars[1]["label"], "{{Q2_H}}": str(bar_heights[1]),
        "{{Q3_VAL}}": bars[2]["texto"], "{{Q3_CRESC}}": bars[2]["crescimento"],
        "{{Q3_LBL}}": bars[2]["label"], "{{Q3_H}}": str(bar_heights[2]),
        "{{LUCRO_12M}}": data["lucro_12m"],
        "{{LPA}}": data["lpa"],
        "{{LUCRO_NOTA}}": data["lucro_nota"],
        "{{PAYOUT_PCT}}": str(int(round(payout))),
        "{{PAYOUT_OFFSET}}": str(donut_offset),
        "{{DIV_TOTAL_ANO}}": data["dividendos"]["total_pago_ano"],
        "{{DIV_ACAO_12M}}": data["dividendos"]["por_acao_12m"],
        "{{DIV_YIELD_12M}}": data["dividendos"]["yield_12m"],
        "{{DIV_NOTA}}": data["dividendos"]["nota_rodape"],
        "{{PAY_1_MES}}": data["dividendos"]["pagamentos"][0]["mes"],
        "{{PAY_1_VAL}}": data["dividendos"]["pagamentos"][0]["valor"],
        "{{PAY_2_MES}}": data["dividendos"]["pagamentos"][1]["mes"],
        "{{PAY_2_VAL}}": data["dividendos"]["pagamentos"][1]["valor"],
        "{{PAY_3_MES}}": data["dividendos"]["pagamentos"][2]["mes"],
        "{{PAY_3_VAL}}": data["dividendos"]["pagamentos"][2]["valor"],
        "{{PAY_4_MES}}": data["dividendos"]["pagamentos"][3]["mes"],
        "{{PAY_4_VAL}}": data["dividendos"]["pagamentos"][3]["valor"],
        "{{PAY_5_MES}}": data["dividendos"]["pagamentos"][4]["mes"],
        "{{PAY_5_VAL}}": data["dividendos"]["pagamentos"][4]["valor"],
        "{{ACAO_SUBTITULO}}": a["subtitulo"],
        "{{ACAO_VAR_PRECO}}": a["variacao_preco"],
        "{{ACAO_VAR_PRECO_DESC}}": a["variacao_preco_desc"],
        "{{ACAO_RETORNO_TOTAL}}": a["retorno_total"],
        "{{ACAO_RETORNO_TOTAL_DESC}}": a["retorno_total_desc"],
        "{{ACAO_MIN_52S}}": fmt_brl(a["min_52s"]),
        "{{ACAO_MAX_52S}}": fmt_brl(a["max_52s"]),
        "{{RANGE_PCT}}": str(range_pct),
        "{{VALOR_MERCADO}}": a["valor_mercado"],
        "{{SVG_LINE_D}}": chart["line_d"],
        "{{SVG_AREA_D}}": chart["area_d"],
        "{{START_X}}": str(chart["start_x"]), "{{START_Y}}": str(chart["start_y"]), "{{START_LBL}}": chart["start_lbl"],
        "{{PEAK_X}}": str(chart["peak_x"]), "{{PEAK_Y}}": str(chart["peak_y"]), "{{PEAK_LBL}}": chart["peak_lbl"],
        "{{PEAK_RECT_X}}": str(chart["peak_rect_x"]),
        "{{END_X}}": str(chart["end_x"]), "{{END_Y}}": str(chart["end_y"]), "{{END_LBL}}": chart["end_lbl"],
        "{{IND_1_SIGLA}}": data["indicadores"][0]["sigla"],
        "{{IND_1_VAL}}": data["indicadores"][0]["valor"],
        "{{IND_1_EXP}}": data["indicadores"][0]["explicacao"],
        "{{IND_2_SIGLA}}": data["indicadores"][1]["sigla"],
        "{{IND_2_VAL}}": data["indicadores"][1]["valor"],
        "{{IND_2_EXP}}": data["indicadores"][1]["explicacao"],
        "{{IND_3_SIGLA}}": data["indicadores"][2]["sigla"],
        "{{IND_3_VAL}}": data["indicadores"][2]["valor"],
        "{{IND_3_EXP}}": data["indicadores"][2]["explicacao"],
        "{{IND_4_SIGLA}}": data["indicadores"][3]["sigla"],
        "{{IND_4_VAL}}": data["indicadores"][3]["valor"],
        "{{IND_4_EXP}}": data["indicadores"][3]["explicacao"],
        "{{FONTES}}": data["fontes"],
    }

    for key, val in replacements.items():
        html = html.replace(key, str(val))

    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")


async def gerar_tts_cenas(narracao, work_dir: Path):
    import edge_tts

    paths = []
    for idx, texto in enumerate(narracao, start=1):
        mp3 = work_dir / f"s{idx}_raw.mp3"
        communicate = edge_tts.Communicate(texto, VOICE)
        await communicate.save(str(mp3))
        paths.append(mp3)
    return paths


def get_duration(audio_path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ],
        text=True,
    ).strip()
    return float(out)


def montar_audio_mestre(raw_clips, work_dir: Path) -> Path:
    fitted = []
    for idx, (clip, (start, end)) in enumerate(zip(raw_clips, SCENE_WINDOWS), start=1):
        target = end - start
        dur = get_duration(clip)
        tempo = max(1.0, min(1.5, dur / target)) if dur > target else 1.0
        wav = work_dir / f"s{idx}_fit.wav"
        run([
            "ffmpeg", "-y", "-v", "error", "-i", str(clip),
            "-af", f"atempo={tempo:.3f},apad=whole_dur={target:.2f}",
            "-t", f"{target:.2f}", str(wav),
        ])
        fitted.append(wav)

    master = work_dir / "narration_master.wav"
    delays = []
    inputs = []
    mix_labels = []
    for idx, (wav, (start, _)) in enumerate(zip(fitted, SCENE_WINDOWS)):
        inputs += ["-i", str(wav)]
        ms = int(round(start * 1000))
        delays.append(f"[{idx}:a]adelay={ms}|{ms}[a{idx}]")
        mix_labels.append(f"[a{idx}]")

    fc = ";".join(delays) + ";" + "".join(mix_labels) + (
        f"amix=inputs={len(fitted)}:normalize=0:duration=longest,"
        "apad=whole_dur=54,loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    run([
        "ffmpeg", "-y", "-v", "error", *inputs,
        "-filter_complex", fc, "-map", "[aout]",
        "-ar", "44100", "-ac", "2", "-t", "54", str(master),
    ])
    return master


def srt_to_ass(srt_path: Path, ass_path: Path):
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Reels,Arial,44,&H00FFFFFF,&H0000BFFF,&H00041226,&HC8041226,-1,0,0,0,100,100,0,0,3,18,0,2,70,70,115,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    blocks = srt_path.read_text(encoding="utf-8").strip().split("\n\n")
    lines = []
    for block in blocks:
        parts = block.splitlines()
        if len(parts) < 3 or "-->" not in parts[1]:
            continue
        start_s, end_s = [p.strip().replace(",", ".")[:-1] for p in parts[1].split("-->")]
        text = "\\N".join(parts[2:])
        lines.append(f"Dialogue: 0,{start_s},{end_s},Reels,,0,0,0,,{text}")
    ass_path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Gera vídeo animado de ação (1080x1920) com áudio e legenda.")
    parser.add_argument("json_file", help="Caminho para o arquivo JSON da ação (ex: exemplos/CXSE3.json)")
    parser.add_argument("--dry-run", action="store_true", help="Apenas gera o HTML em build/<TICKER>/index.html")
    parser.add_argument("--sem-audio", action="store_true", help="Renderiza apenas o vídeo silencioso")
    args = parser.parse_args()

    json_path = Path(args.json_file).resolve()
    data = json.loads(json_path.read_text(encoding="utf-8"))
    ticker = data["ticker"].upper()

    work_dir = BUILD_DIR / ticker
    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Copia gsap.min.js se existir no template
    gsap_src = TEMPLATE_HTML.parent / "gsap.min.js"
    if gsap_src.exists():
        shutil.copy2(gsap_src, work_dir / "gsap.min.js")

    out_html = work_dir / "index.html"
    render_html(data, out_html)
    print(f"✅ HTML gerado: {out_html}")

    if args.dry_run:
        return

    silent_mp4 = work_dir / f"{ticker}_silent.mp4"
    run(["hyperframes", "render", "-o", str(silent_mp4), "--fps", "30", "--quality", "draft"], cwd=work_dir)

    final_mp4 = OUT_DIR / f"{ticker}_final.mp4"
    if args.sem_audio:
        shutil.copy2(silent_mp4, final_mp4)
        print(f"🎉 Vídeo salvo em: {final_mp4}")
        return

    print("🎙️ Gerando narração com edge-tts...")
    raw_clips = asyncio.run(gerar_tts_cenas(data["narracao"], work_dir))
    master_wav = montar_audio_mestre(raw_clips, work_dir)

    print("📝 Gerando legendas com Whisper...")
    run([
        "whisper", str(master_wav),
        "--model", "base", "--language", "pt",
        "--output_format", "srt", "--output_dir", str(work_dir),
    ])
    srt_path = work_dir / "narration_master.srt"
    ass_path = work_dir / "legendas.ass"
    srt_to_ass(srt_path, ass_path)

    print("🎬 Unindo vídeo + áudio + legendas com FFmpeg...")
    run([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(silent_mp4),
        "-i", str(master_wav),
        "-vf", "ass=legendas.ass",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(final_mp4),
    ], cwd=work_dir)

    print(f"\n🎉 Vídeo pronto com áudio e legendas: {final_mp4}")


if __name__ == "__main__":
    main()
