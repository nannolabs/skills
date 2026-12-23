"""Transcrição certinha com o tempo de cada palavra NA VOZ FINAL: o texto corrigido de cada frase
(montagem.json) alinhado aos tempos que o Whisper achou na voz montada (transcricao_final.json).
É o que alimenta a legenda palavra por palavra e o tempo dos cortes da edição.

Antes: python -E -P transcrever.py <pasta>/voz_final.wav <pasta>/transcricao_final.json --vocab "..."
Uso:   python -E -P alinhar_palavras.py <pasta>
Saída: <pasta>/palavras.json  [{"frase": n, "w": "palavra", "ini": s, "fim": s}, ...]
"""
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path


def norm(w):
    w = unicodedata.normalize("NFKD", w.lower())
    w = "".join(c for c in w if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9%]", "", w)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    base = Path(sys.argv[1]).resolve()
    mont = json.loads((base / "montagem.json").read_text(encoding="utf-8"))
    wh = json.loads((base / "transcricao_final.json").read_text(encoding="utf-8"))

    ref = []   # palavras corrigidas, com a frase de origem
    for c in mont["clipes"]:
        for w in c["texto"].split():
            ref.append({"frase": c["n"], "w": w, "fala_ini": c["fala_ini"], "fala_fim": c["fala_fim"]})
    hyp = [w for s in wh for w in s["palavras"]]

    a = [norm(r["w"]) for r in ref]
    b = [norm(h["w"]) for h in hyp]
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                ref[i1 + k]["ini"], ref[i1 + k]["fim"] = hyp[j1 + k]["ini"], hyp[j1 + k]["fim"]
        elif tag == "replace" and j2 > j1:
            # n palavras do texto ↔ m palavras ouvidas: divide o trecho proporcionalmente
            t0, t1 = hyp[j1]["ini"], hyp[j2 - 1]["fim"]
            n = i2 - i1
            for k in range(n):
                ref[i1 + k]["ini"] = t0 + (t1 - t0) * k / n
                ref[i1 + k]["fim"] = t0 + (t1 - t0) * (k + 1) / n

    # o que sobrou sem tempo: interpola entre os vizinhos (dentro da mesma frase)
    for k, r in enumerate(ref):
        if "ini" in r:
            continue
        ant = next((ref[j] for j in range(k - 1, -1, -1) if "fim" in ref[j]), None)
        pro_i = next((j for j in range(k + 1, len(ref)) if "ini" in ref[j]), None)
        t0 = ant["fim"] if ant else r["fala_ini"]
        t1 = ref[pro_i]["ini"] if pro_i is not None else r["fala_fim"]
        faltam = [j for j in range(k, len(ref) if pro_i is None else pro_i) if "ini" not in ref[j]]
        passo = (t1 - t0) / max(1, len(faltam))
        for q, j in enumerate(faltam):
            ref[j]["ini"], ref[j]["fim"] = t0 + passo * q, t0 + passo * (q + 1)

    # cada palavra fica dentro da sua frase e sem voltar no tempo
    ult = 0.0
    for r in ref:
        r["ini"] = max(r["ini"], r["fala_ini"] - 0.05, ult)
        r["fim"] = max(r["fim"], r["ini"] + 0.06)
        ult = r["ini"]
    out = [{"frase": r["frase"], "w": r["w"], "ini": round(r["ini"], 3), "fim": round(r["fim"], 3)} for r in ref]
    (base / "palavras.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    for c in mont["clipes"]:
        ws = [o for o in out if o["frase"] == c["n"]]
        if ws:
            print(f'{c["n"]:2d} {ws[0]["ini"]:6.2f}-{ws[-1]["fim"]:6.2f}  ' + " ".join(f'{o["w"]}@{o["ini"]:.2f}' for o in ws))


if __name__ == "__main__":
    main()
