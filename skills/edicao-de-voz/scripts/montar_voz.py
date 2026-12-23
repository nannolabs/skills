"""Monta a narração final a partir da gravação bruta (edição de diálogo).

- usa o melhor take de cada frase (lista em takes.json, com o trecho de cada uma na gravação)
- acha o início/fim exato da fala pela energia (ignora estalo de boca e respiro nas pontas)
- encurta as pausas internas (respiro/silêncio no meio da frase)
- emenda em J-cut: cada frase num clipe, alternando A1/A2, e a próxima ENTRA ANTES da anterior
  terminar (sobreposição em cima da última palavra); a anterior some por baixo da próxima
- limpa (zumbido grave + chiado), trata a voz (EQ, de-esser, 2 compressores) e deixa em -11 LUFS

Uso: python -E -P montar_voz.py <takes.json> [--saida <pasta>] [--alvo -11] [--sem-tratamento]

takes.json:
{
  "fonte": "bruto48.wav",                      (relativo à pasta do takes.json, ou caminho absoluto)
  "takes": [
    {"ini": 5.40, "fim": 10.95, "texto": "Esse vídeo bateu...", "sobreposicao": 0.0},
    {"ini": 11.65, "fim": 12.30, "texto": "Se liga.", "sobreposicao": 0.16},
    {"ini": 52.98, "fim": 53.31, "texto": "numa", "corte_exato_fim": true, "sobreposicao": -0.03},
    {"ini": 54.70, "fim": 56.90, "texto": "pasta onde...", "corte_exato_ini": true, "sobreposicao": "colado"}
  ],
  "config": {"ON_DB": -40, ...},                (opcional: sobrepõe os parâmetros de detecção)
  "tratamento": {"zumbido_hz": 91, "nr": 10}   (opcional: sem zumbido_hz ele detecta sozinho)
}
sobreposicao: segundos que a frase entra antes da anterior acabar (0,10–0,16 é o padrão dele);
  negativo = respiro entre as frases; "colado" = emenda no meio da frase (sem sobrepor, crossfade curto).
corte_exato_ini / corte_exato_fim: usa o tempo do take como está (sem procurar a fala pela energia) —
  pra emendar no meio de frase ou cortar um respiro grudado na palavra.

Saídas (na pasta de saída): voz_montada.wav (sem tratamento), voz_final.wav (tratada) e montagem.json.
"""
import argparse
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 48000
COLADO = "colado"
P = {
    "FR": 0.010,          # janela de energia (10 ms)
    "ON_DB": -40.0,       # começo da fala: ON_N janelas seguidas acima disso (estalo de boca não conta)
    "ON_N": 3,
    "OFF_DB": -49.0,      # fim da fala (pega o fim do "s"): OFF_N janelas seguidas acima disso
    "OFF_N": 2,
    "PAUSA_DB": -46.0,    # pausa interna
    "PAUSA_MIN": 0.16,    # pausas maiores que isso são encurtadas…
    "PAUSA_FICA": 0.07,   # …pra isso
    "PRE": 0.03,          # folga antes do começo da fala
    "POS": 0.06,          # folga depois do fim da fala
    "FADE_IN": 0.012,
    "XF": 0.008,          # crossfade das emendas internas
}
T = {   # cadeia de tratamento (ffmpeg)
    "hp_hz": 100, "zumbido_hz": None, "zumbido_ganho": -12, "nr": 10, "nf": -58,
    "embolado_hz": 220, "embolado_ganho": -2.5, "presenca_hz": 3300, "presenca_ganho": 2.5, "ar_ganho": 1,
    "deesser": 0.35, "limite": 0.84,
}


def ler_wav(p):
    with wave.open(str(p)) as w:
        sr, n, sw, ch = w.getframerate(), w.getnframes(), w.getsampwidth(), w.getnchannels()
        raw = w.readframes(n)
    if sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        x = b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)
        x = np.where(x >= 1 << 23, x - (1 << 24), x).astype(np.float32) / (1 << 23)
    else:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        raise SystemExit(f"a fonte precisa estar em {SR} Hz (use preparar_audio.py): {p} está em {sr} Hz")
    return x


def gravar_wav(p, x):
    x = np.clip(x, -1, 1)
    i = (x * 8388607).astype(np.int32)
    b = np.empty((i.size, 3), dtype=np.uint8)
    b[:, 0] = i & 0xFF
    b[:, 1] = (i >> 8) & 0xFF
    b[:, 2] = (i >> 16) & 0xFF
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(b.tobytes())


class Montagem:
    def __init__(self, x):
        self.X = x
        self.H = int(SR * P["FR"])

    def db_em(self, t0, t1):
        seg = self.X[int(t0 * SR):int(t1 * SR)]
        n = len(seg) // self.H
        seg = seg[:n * self.H].reshape(n, self.H)
        return 20 * np.log10(np.sqrt((seg ** 2).mean(axis=1)) + 1e-9)

    @staticmethod
    def seguidos(mask, n):
        """índices k em que mask[k..k+n-1] são todos True"""
        ok = np.ones(len(mask) - n + 1, dtype=bool)
        for j in range(n):
            ok &= mask[j:len(mask) - n + 1 + j]
        return np.where(ok)[0]

    def fala(self, a, b, exato_a, exato_b):
        """(ini, fim) da fala dentro do take, pela energia."""
        d = self.db_em(a, b)
        ts = a + np.arange(len(d)) * P["FR"]
        on = self.seguidos(d > P["ON_DB"], P["ON_N"])
        off = self.seguidos(d > P["OFF_DB"], P["OFF_N"])
        if (not exato_a and not len(on)) or (not exato_b and not len(off)):
            raise SystemExit(f"take {a:.2f}-{b:.2f}: não achei fala (confira o trecho com envelope.py)")
        ini = a if exato_a else float(ts[on[0]])
        fim = b if exato_b else float(ts[off[-1] + P["OFF_N"] - 1] + P["FR"])
        return round(ini, 4), round(fim, 4)

    def pausas(self, ini, fim):
        """Silêncios/respiros internos a encurtar: [(p0, p1)] no tempo da fonte."""
        d = self.db_em(ini, fim)
        ts = ini + np.arange(len(d)) * P["FR"]
        baixo = d < P["PAUSA_DB"]
        out, k = [], 0
        while k < len(d):
            if baixo[k]:
                j = k
                while j < len(d) and baixo[j]:
                    j += 1
                t0, t1 = ts[k], ts[j - 1] + P["FR"]
                if t1 - t0 >= P["PAUSA_MIN"] and t0 > ini + 0.15 and t1 < fim - 0.12:
                    meio = P["PAUSA_FICA"] / 2
                    out.append((round(float(t0 + meio), 4), round(float(t1 - meio), 4)))
                k = j
            else:
                k += 1
        return out

    def recortar(self, a, b, cortes):
        """Áudio de a até b sem as pausas internas (emendas com crossfade curto)."""
        pedacos, t = [], a
        for p0, p1 in cortes:
            pedacos.append((t, p0))
            t = p1
        pedacos.append((t, b))
        xf = int(P["XF"] * SR)
        out = np.zeros(0, np.float32)
        for k, (p, q) in enumerate(pedacos):
            seg = self.X[int(p * SR):int(q * SR)].copy()
            if k and len(out) >= xf and len(seg) >= xf:
                seg[:xf] *= rampa(xf, True)
                out[-xf:] *= rampa(xf, False)
                out[-xf:] += seg[:xf]
                out = np.concatenate([out, seg[xf:]])
            else:
                out = np.concatenate([out, seg])
        return out


def rampa(n, sobe=True):
    r = np.linspace(0, 1, max(n, 0), dtype=np.float32)
    return np.sin(r * np.pi / 2) ** 2 if sobe else np.cos(r * np.pi / 2) ** 2


def montar(m, takes):
    # 1) cada clipe: áudio + onde começa/termina a fala dentro dele
    clipes = []
    for k, tk in enumerate(takes):
        a, b, txt = float(tk["ini"]), float(tk["fim"]), tk.get("texto", "")
        ex_a, ex_b = bool(tk.get("corte_exato_ini", False)), bool(tk.get("corte_exato_fim", False))
        ov = tk.get("sobreposicao", 0.16 if k else 0.0)
        ini, fim = m.fala(a, b, ex_a, ex_b)
        cortes = m.pausas(ini, fim)
        lead = 0.0 if ex_a else P["PRE"]
        tail = 0.0 if ex_b else P["POS"]
        audio = m.recortar(ini - lead, fim + tail, cortes)
        encurtado = sum(p1 - p0 for p0, p1 in cortes)
        clipes.append({"n": k + 1, "trilha": "A1" if k % 2 == 0 else "A2", "texto": txt, "fonte_ini": ini, "fonte_fim": fim,
                       "pausas_cortadas": cortes, "lead": lead, "tail": tail, "ov": ov, "ex_a": ex_a, "ex_b": ex_b,
                       "audio": audio, "fala_dur": (fim - ini) - encurtado})
    # 2) posições na timeline (J-cut com sobreposição)
    for k, c in enumerate(clipes):
        if k == 0:
            c["fala_ini"] = c["lead"]
        else:
            ant = clipes[k - 1]
            c["fala_ini"] = ant["fala_fim"] - (P["XF"] if c["ov"] == COLADO else float(c["ov"]))
        c["fala_fim"] = c["fala_ini"] + c["fala_dur"]
        c["saida_ini"] = c["fala_ini"] - c["lead"]
        c["saida_fim"] = c["saida_ini"] + len(c["audio"]) / SR
    # 3) fades: entrada curtinha; saída por baixo da próxima frase quando ela entra antes
    for k, c in enumerate(clipes):
        a = c["audio"]
        fi = int((P["XF"] if c["ex_a"] else P["FADE_IN"]) * SR)
        a[:fi] *= rampa(fi, True)
        prox = clipes[k + 1] if k + 1 < len(clipes) else None
        if prox and prox["ov"] != COLADO and float(prox["ov"]) > 0:
            # segura a última palavra até a metade da sobreposição e some até o fim dela
            t_fade = prox["fala_ini"] + float(prox["ov"]) * 0.5
            t_zero = c["fala_fim"] + 0.03
        elif prox and prox["ov"] == COLADO:
            t_fade, t_zero = c["saida_fim"] - P["XF"], c["saida_fim"]
        else:
            t_fade, t_zero = c["fala_fim"], c["saida_fim"]
        i0 = max(0, int((t_fade - c["saida_ini"]) * SR))
        i1 = min(len(a), max(i0 + 1, int((t_zero - c["saida_ini"]) * SR)))
        a[i0:i1] *= rampa(i1 - i0, False)
        a[i1:] = 0.0
        c["saida_fim"] = c["saida_ini"] + i1 / SR
    fim_total = clipes[-1]["saida_fim"] + 0.25
    total = np.zeros(int(SR * fim_total) + SR, np.float32)
    for c in clipes:
        i0 = int(round(c["saida_ini"] * SR))
        total[i0:i0 + len(c["audio"])] += c["audio"]
    total = total[:int(SR * fim_total)]
    for c in clipes:
        for key in ("audio", "ex_a", "ex_b", "lead", "tail", "fala_dur"):
            c.pop(key)
        for key in ("fala_ini", "fala_fim", "saida_ini", "saida_fim"):
            c[key] = round(c[key], 4)
    return total, clipes


def detectar_zumbido(x):
    """Frequência do zumbido elétrico (40–200 Hz) medida nos trechos mais silenciosos; None se não houver."""
    hop = int(SR * 0.05)
    n = len(x) // hop
    fr = x[:n * hop].reshape(n, hop)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)
    quietos = fr[db <= np.percentile(db, 20)].reshape(-1)[: SR * 8]
    if len(quietos) < SR:
        return None
    N = 1 << int(np.log2(len(quietos)))
    spec = np.abs(np.fft.rfft(quietos[:N] * np.hanning(N)))
    f = np.fft.rfftfreq(N, 1 / SR)
    banda = (f >= 40) & (f <= 200)
    k = int(np.argmax(np.where(banda, spec, 0)))
    viz = np.median(spec[(f >= f[k] - 40) & (f <= f[k] + 40)])
    if 20 * np.log10(spec[k] / (viz + 1e-12)) < 12:
        return None
    return round(float(f[k]), 1)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-1500:])
    return r


def loud(p):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    bloco = r.split("Summary:")[-1]
    return float(bloco.split("I:")[1].split("LUFS")[0]), float(bloco.split("Peak:")[1].split("dBFS")[0])


def tratar(src, dst, alvo):
    filtros = [f"highpass=f={T['hp_hz']}:poles=2", f"highpass=f={T['hp_hz']}:poles=2"]
    if T["zumbido_hz"]:
        filtros.append(f"equalizer=f={T['zumbido_hz']}:t=q:w=4:g={T['zumbido_ganho']}")
    filtros += [
        f"afftdn=nr={T['nr']}:nf={T['nf']}:tn=1",                                   # chiado de fundo
        f"equalizer=f={T['embolado_hz']}:t=q:w=1.1:g={T['embolado_ganho']}",          # tira o "embolado"
        f"equalizer=f={T['presenca_hz']}:t=q:w=1.0:g={T['presenca_ganho']}",          # presença
        f"highshelf=f=9500:g={T['ar_ganho']}",                                        # um pouco de ar
        f"deesser=i={T['deesser']}:m=0.5:f=0.5:s=o",
        "acompressor=threshold=-24dB:ratio=3.2:attack=4:release=90:knee=4:makeup=1",
        "acompressor=threshold=-14dB:ratio=6:attack=1:release=50:knee=2:makeup=1",
        "pan=stereo|c0=c0|c1=c0",
    ]
    tmp = dst.with_name("_voz_trat.wav")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", ",".join(filtros), "-ar", str(SR), "-c:a", "pcm_s24le", str(tmp)])
    ganho = 0.0
    i, tp = loud(tmp)
    for _ in range(3):   # o limitador muda o loudness: ajusta em até 3 passadas
        ganho += alvo - i
        run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af",
             f"volume={ganho:.2f}dB,alimiter=limit={T['limite']}:attack=2:release=40:level=false", "-c:a", "pcm_s24le", str(dst)])
        i, tp = loud(dst)
        if abs(i - alvo) < 0.15:
            break
    tmp.unlink()
    return i, tp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("takes")
    ap.add_argument("--saida")
    ap.add_argument("--alvo", type=float, default=-11.0)
    ap.add_argument("--sem-tratamento", action="store_true")
    a = ap.parse_args()
    tj = Path(a.takes).resolve()
    cfg = json.loads(tj.read_text(encoding="utf-8"))
    P.update(cfg.get("config", {}))
    T.update(cfg.get("tratamento", {}))
    fonte = Path(cfg["fonte"])
    fonte = fonte if fonte.is_absolute() else (tj.parent / fonte).resolve()
    out = Path(a.saida).resolve() if a.saida else tj.parent
    out.mkdir(parents=True, exist_ok=True)
    x = ler_wav(fonte)
    if T["zumbido_hz"] is None and "zumbido_hz" not in cfg.get("tratamento", {}):
        T["zumbido_hz"] = detectar_zumbido(x)
        print(f"zumbido detectado: {T['zumbido_hz'] or 'nenhum'} Hz")
    total, clipes = montar(Montagem(x), cfg["takes"])
    bruta = out / "voz_montada.wav"
    gravar_wav(bruta, total)
    dur = round(len(total) / SR, 3)
    res = {"duracao": dur, "fonte": str(fonte), "tratamento": dict(T), "clipes": clipes}
    if not a.sem_tratamento:
        i, tp = tratar(bruta, out / "voz_final.wav", a.alvo)
        res["loudness"] = {"I": i, "pico": tp}
    (out / "montagem.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    for c in clipes:
        ov = c["ov"] if c["ov"] == COLADO else f'{float(c["ov"]):+.2f}'
        print(f'{c["n"]:2d} {c["trilha"]} fala {c["fala_ini"]:6.2f}-{c["fala_fim"]:6.2f}  clipe {c["saida_ini"]:6.2f}-{c["saida_fim"]:6.2f}'
              f'  sobrepõe {ov}  fonte {c["fonte_ini"]:7.2f}  {c["texto"][:48]}')
    if a.sem_tratamento:
        print(f"duração {dur:.2f}s (sem tratamento)")
    else:
        print(f"duração {dur:.2f}s · voz final {res['loudness']['I']:.1f} LUFS · pico {res['loudness']['pico']:.1f} dBFS")


if __name__ == "__main__":
    main()
