"""Gera o MP4 de revisão do áudio (a "visualização" que a pessoa escuta antes de aprovar):
a voz final tocando, o número e o texto de cada frase ("FRASE 12/21 · A2"), a forma de onda ao vivo
e a timeline A1/A2 (J-cut) com o cursor andando — pra ela apontar ajuste pelo número da frase.

Uso: python -E -P revisao_audio.py <pasta_com_montagem.json> [--saida <arquivo.mp4>]
Lê montagem.json + voz_final.wav da pasta e a gravação bruta indicada em montagem.json["fonte"].
Saída padrão: <pasta>/../revisao/01-audio-revisao.mp4
"""
import argparse
import json
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONTES = Path(__file__).resolve().parent.parent / "assets" / "fonts"
W, H = 720, 1280


def ler(p):
    with wave.open(str(p)) as w:
        sr, sw, ch = w.getframerate(), w.getsampwidth(), w.getnchannels()
        raw = w.readframes(w.getnframes())
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        x = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        x = np.where(x >= 1 << 23, x - (1 << 24), x).astype(np.float32) / (1 << 23)
    else:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return sr, x


def ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass_txt(s):
    return s.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--saida")
    a = ap.parse_args()
    pasta = Path(a.pasta).resolve()
    mont = json.loads((pasta / "montagem.json").read_text(encoding="utf-8"))
    dur, clipes = mont["duracao"], mont["clipes"]
    saida = Path(a.saida).resolve() if a.saida else pasta.parent / "revisao" / "01-audio-revisao.mp4"
    saida.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="revisao_", dir=saida.parent))
    (tmp / "fonts").mkdir()
    for f in ("Montserrat-ExtraBold.ttf", "Montserrat-Bold.ttf"):
        shutil.copy(FONTES / f, tmp / "fonts" / f)

    # timeline A1/A2 (estilo Premiere) com a forma de onda de cada clipe e o número da frase
    sr, x = ler(mont["fonte"])
    TW, TH = 680, 250
    tl = Image.new("RGB", (TW, TH), (30, 30, 34))
    d = ImageDraw.Draw(tl)
    f_small = ImageFont.truetype(str(FONTES / "Montserrat-Bold.ttf"), 16)
    px_s = TW / dur
    lane = {"A1": 40, "A2": 140}
    passo = 5 if dur <= 90 else 10
    for k in range(0, int(dur) + 1, passo):
        xx = int(k * px_s)
        d.line([(xx, 0), (xx, 22)], fill=(90, 90, 98), width=1)
        d.text((xx + 3, 2), f"{k}s", font=f_small, fill=(140, 140, 150))
    for nome, y in lane.items():
        d.text((4, y + 30), nome, font=f_small, fill=(120, 120, 130))
    for c in clipes:
        y = lane[c["trilha"]]
        x0, x1 = int(c["saida_ini"] * px_s), int(c["saida_fim"] * px_s)
        d.rectangle([x0, y, x1, y + 80], fill=(44, 94, 30), outline=(120, 200, 90))
        seg = x[int(c["fonte_ini"] * sr):int(c["fonte_fim"] * sr)]
        n = max(1, x1 - x0)
        for i in range(n):
            p = seg[int(i * len(seg) / n):int((i + 1) * len(seg) / n)]
            amp = float(np.abs(p).max()) if len(p) else 0.0
            hh = int(min(1.0, amp * 1.6) * 34)
            d.line([(x0 + i, y + 46 - hh), (x0 + i, y + 46 + hh)], fill=(170, 230, 130))
        d.text((x0 + 3, y + 62), str(c["n"]), font=f_small, fill=(255, 255, 255))
    tl.save(tmp / "timeline.png")

    # legendas: número/trilha em cima, texto da frase no meio
    ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 0", "",
           "[V4+ Styles]",
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
           "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           "Style: Frase,Montserrat ExtraBold,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,3,0,5,50,50,0,1",
           "Style: Num,Montserrat ExtraBold,34,&H0030D0F8,&H0030D0F8,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,8,40,40,90,1",
           "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for k, c in enumerate(clipes):
        t0 = c["fala_ini"] if k else 0.0
        t1 = clipes[k + 1]["fala_ini"] if k + 1 < len(clipes) else dur
        ass.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},Num,,0,0,0,,FRASE {c['n']}/{len(clipes)}  ·  {c['trilha']}")
        ass.append(f"Dialogue: 0,{ts(t0)},{ts(t1)},Frase,,0,0,0,,{{\\pos(360,400)}}{ass_txt(c.get('texto', ''))}")
    (tmp / "revisao.ass").write_text("\n".join(ass), encoding="utf-8-sig")

    fc = (
        "[1:a]asplit=2[aout][aw];"
        "[aw]showwaves=s=680x150:mode=cline:colors=0xF8D030:scale=sqrt:draw=full:r=30,format=rgba[w];"
        "[0:v][w]overlay=20:640[b1];"
        "[b1][2:v]overlay=20:880[b2];"
        f"[b2][3:v]overlay=x='20+680*t/{dur}':y=870[b3];"
        "[b3]drawtext=fontfile=fonts/Montserrat-Bold.ttf:text='%{pts\\:hms}':x=(w-tw)/2:y=1180:fontsize=30:fontcolor=0x9A9AA6,"
        "subtitles=revisao.ass:fontsdir=fonts[v]"
    )
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "lavfi", "-i", f"color=c=0x12141A:s={W}x{H}:r=30:d={dur}",
           "-i", str(pasta / "voz_final.wav"),
           "-loop", "1", "-framerate", "30", "-t", str(dur), "-i", "timeline.png",
           "-f", "lavfi", "-i", f"color=c=white:s=4x270:r=30:d={dur}",
           "-filter_complex", fc, "-map", "[v]", "-map", "[aout]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", "revisao.mp4"]
    r = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])
    shutil.move(str(tmp / "revisao.mp4"), str(saida))
    shutil.copy(tmp / "timeline.png", saida.with_name("timeline.png"))
    shutil.rmtree(tmp, ignore_errors=True)
    print("ok", saida)


if __name__ == "__main__":
    main()
