"""Extrai a voz da gravação (vídeo ou áudio) em dois WAVs mono:
  bruto48.wav  48 kHz / 24 bit  → usado na montagem (qualidade cheia)
  bruto16.wav  16 kHz / 16 bit  → usado pelo Whisper (transcrição) e pelo envelope

Uso: python -E -P preparar_audio.py <gravacao.mp4|.wav|.mov|...> <pasta_saida>
"""
import subprocess
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    for nome, sr, fmt in (("bruto48.wav", 48000, "pcm_s24le"), ("bruto16.wav", 16000, "pcm_s16le")):
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", str(sr), "-c:a", fmt, str(out / nome)],
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr[-1500:])
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out / "bruto48.wav")],
                       capture_output=True, text=True)
    print(f"ok: {out / 'bruto48.wav'} e bruto16.wav ({float(r.stdout.strip() or 0):.1f} s)")


if __name__ == "__main__":
    main()
