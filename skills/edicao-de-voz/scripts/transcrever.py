"""Transcreve o áudio com o tempo de cada palavra (faster-whisper).

Uso: python -E -P transcrever.py <entrada.wav> <saida.json> [--vocab "nomes, marcas, termos do roteiro"] [--modelo small] [--idioma pt]

--vocab: nomes próprios e jargões que aparecem na fala (ajuda o Whisper a escrever certo).
Saída: [{"ini", "fim", "texto", "palavras": [{"w", "ini", "fim", "p"}]}]
"""
import argparse
import json

from faster_whisper import WhisperModel


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--vocab", default="IA, reel, visualizações, meme, legenda, efeito sonoro, timeline.")
    ap.add_argument("--modelo", default="small")
    ap.add_argument("--idioma", default="pt")
    a = ap.parse_args()
    model = WhisperModel(a.modelo, device="cpu", compute_type="int8")
    segs, _info = model.transcribe(a.entrada, language=a.idioma, word_timestamps=True, vad_filter=False, beam_size=5,
                                   condition_on_previous_text=False, initial_prompt=a.vocab)
    dados = []
    for s in segs:
        dados.append({
            "ini": round(s.start, 3), "fim": round(s.end, 3), "texto": s.text.strip(),
            "palavras": [{"w": w.word.strip(), "ini": round(w.start, 3), "fim": round(w.end, 3), "p": round(w.probability, 3)} for w in s.words],
        })
        print(f"{s.start:7.2f}-{s.end:7.2f}  {s.text.strip()}", flush=True)
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
