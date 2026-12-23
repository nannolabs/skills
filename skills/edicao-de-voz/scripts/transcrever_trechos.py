"""Transcreve cada trecho de fala separadamente. Mais preciso que a transcrição corrida em gravação
com muita repetição (o Whisper corrido tende a "pular" takes repetidos e a errar o tempo das palavras).

Uso:
  python -E -P transcrever_trechos.py <bruto16.wav> <saida.json> --auto            (acha os trechos pela energia)
  python -E -P transcrever_trechos.py <bruto16.wav> <saida.json> 5.4-10.9 11.6-12.3 (trechos na mão, em segundos)
Opções: --vocab "termos, ..."  --modelo small  --idioma pt
Saída: [{"ini", "fim", "texto", "palavras": [...]}] com tempos no relógio da gravação.
"""
import argparse
import json
import wave

import numpy as np
from faster_whisper import WhisperModel


def ler(p):
    with wave.open(p) as w:
        sr, sw = w.getframerate(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        x = b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)
        x = np.where(x >= 1 << 23, x - (1 << 24), x).astype(np.float32) / (1 << 23)
    else:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return sr, x


def trechos_auto(x, sr, limiar=-42.0, juntar=0.55, minimo=0.25, folga=0.15):
    """Regiões de fala: janelas de 20 ms acima de `limiar` dB, juntando buracos menores que `juntar` s."""
    hop = int(sr * 0.02)
    n = len(x) // hop
    db = 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-9)
    fala = db > limiar
    regs, k = [], 0
    while k < n:
        if fala[k]:
            j = k
            while j < n and fala[j]:
                j += 1
            regs.append([k * 0.02, j * 0.02])
            k = j
        else:
            k += 1
    juntos = []
    for r in regs:
        if juntos and r[0] - juntos[-1][1] < juntar:
            juntos[-1][1] = r[1]
        else:
            juntos.append(r)
    dur = len(x) / sr
    return [(max(0.0, a - folga), min(dur, b + folga)) for a, b in juntos if b - a >= minimo]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("trechos", nargs="*")
    ap.add_argument("--auto", action="store_true")
    ap.add_argument("--vocab", default="IA, reel, roteiro, meme, legenda, efeito sonoro.")
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--idioma", default="pt")
    a = ap.parse_args()
    sr, audio = ler(a.entrada)
    if a.auto:
        trechos = trechos_auto(audio, sr)
    else:
        trechos = [tuple(float(v) for v in t.split("-")) for t in a.trechos]
    if not trechos:
        raise SystemExit("nenhum trecho: passe --auto ou ini-fim")
    model = WhisperModel(a.modelo, device="cpu", compute_type="int8")
    res = []
    for t0, t1 in trechos:
        a0, b0 = max(0.0, t0 - 0.25), t1 + 0.25
        seg = audio[int(a0 * sr):int(b0 * sr)]
        if sr != 16000:   # o Whisper trabalha em 16 kHz
            n16 = int(len(seg) * 16000 / sr)
            seg = np.interp(np.linspace(0, len(seg) - 1, n16), np.arange(len(seg)), seg).astype(np.float32)
        segs, _ = model.transcribe(seg, language=a.idioma, word_timestamps=True, vad_filter=False, beam_size=5,
                                   condition_on_previous_text=False, initial_prompt=a.vocab)
        palavras = [{"w": w.word.strip(), "ini": round(a0 + w.start, 3), "fim": round(a0 + w.end, 3), "p": round(w.probability, 3)}
                    for s in segs for w in s.words]
        texto = " ".join(p["w"] for p in palavras)
        res.append({"ini": round(t0, 3), "fim": round(t1, 3), "texto": texto, "palavras": palavras})
        print(f"{t0:7.2f}-{t1:7.2f}  {texto}", flush=True)
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
