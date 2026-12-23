"""Mostra a energia (dB RMS, janelas de 20 ms) de trechos do áudio, pra achar o ponto exato de corte
(o vale entre duas palavras, onde começa um respiro, onde o "s" final morre).

Uso: python -E -P envelope.py <audio.wav> ini-fim [ini-fim ...]
"""
import sys
import wave

import numpy as np


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    with wave.open(sys.argv[1]) as w:
        sr, n, sw = w.getframerate(), w.getnframes(), w.getsampwidth()
        raw = w.readframes(n)
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        x = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        x = np.where(x >= 1 << 23, x - (1 << 24), x).astype(np.float32) / (1 << 23)
    else:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    hop = int(sr * 0.02)
    for arg in sys.argv[2:]:
        a, b2 = (float(v) for v in arg.split("-"))
        print(f"=== {a:.2f}-{b2:.2f}")
        t = a
        while t < b2:
            i = int(t * sr)
            seg = x[i:i + hop]
            db = 20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-9) if len(seg) else -120.0
            print(f"{t:7.2f} {db:6.1f} " + "#" * max(0, int((db + 60) / 2)))
            t += 0.02


if __name__ == "__main__":
    main()
