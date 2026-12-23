"""Mede um vídeo de referência (reel, short, TikTok ou trecho de vídeo longo) pro estudo de referências.

Uso:
  python analisar_video.py <video> <pasta_saida> [--idioma pt] [--modelo small] [--sem-fala] [--de 0] [--ate 180]

Gera na pasta de saída:
  metricas.json    ritmo da imagem (trocas, planos, tela parada) e da fala (palavras/s, % com voz, pausas)
  transcricao.md   a fala com o tempo de cada frase
  gancho.jpg       12 quadros dos 3 primeiros segundos medidos (um a cada 0,25 s, da esquerda pra direita)
  segundos_NN.jpg  folhas de 24 quadros (8x3); o passo entre quadros está em metricas.json -> folhas_passo_s
                   (1 s em vídeo curto; maior em vídeo longo, pra não passar de ~6 folhas)
  quadro_00.jpg    o primeiro quadro em tamanho grande (dá pra ler fonte, contorno e tamanho da legenda)
  quadro_meio.jpg  um quadro do meio, também grande

--vocab "Claude, CapCut, Canva": nomes que aparecem na fala (ajuda a transcrição a escrever certo).

--de / --ate medem só uma janela do vídeo (em segundos). Útil em vídeo longo: a abertura é o que mais importa.
Os tempos em trocas_detalhe e na transcrição são do vídeo original.

Precisa de ffmpeg/ffprobe no PATH e numpy. A fala usa faster-whisper (pip install faster-whisper);
sem ele, o script mede só a imagem e avisa. Lê o vídeo em fluxo, então funciona com pouca RAM.

Os limiares são relativos: os números servem pra comparar vídeos medidos com este mesmo script,
não com números de outra ferramenta.
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

FPS_ANALISE = 30          # 30 q/s: o corte vira um pico isolado e o movimento (zoom, meme em vídeo) se dilui
LARG, ALT = 72, 128       # quadro reduzido, em tons de cinza
BLOCO = 8                 # compara a média de blocos 8x8: ignora zoom e tremida, pega troca de imagem
LIMIAR_TROCA = 0.03       # mudança mínima (0–1) pra contar troca de imagem
RAZAO_TROCA = 3.0         # a troca tem que ser N vezes maior que o movimento ao redor (±8 quadros)
VIZINHOS = 8
INTERVALO_MIN = 0.2       # ignora "trocas" mais perto que isso uma da outra e do começo da janela
LIMIAR_PARADA = 0.003     # segundo com movimento médio abaixo disso conta como tela parada
FOLGA_FALA = 0.3          # buraco entre palavras menor que isso ainda conta como fala contínua
MAX_FOLHAS = 6
# Calibrado em 4 reels de estilos diferentes (memes rápidos, rosto + grafismo, gameplay, tela com pixel art):
# a taxa de trocas ficou entre -13% e +24% da medição de referência; no reel de memes, 13 de 14 trocas no ponto certo.


def rodar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def probe(video):
    info = json.loads(rodar(["ffprobe", "-v", "error", "-print_format", "json",
                             "-show_streams", "-show_format", str(video)]))
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    dur = float(info["format"].get("duration") or v.get("duration") or 0)
    return {
        "duracao_video": round(dur, 2),
        "largura": int(v["width"]),
        "altura": int(v["height"]),
        "fps": round(fps, 2),
        "tem_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
    }


def entrada(video, de, dur):
    """Argumentos de entrada do ffmpeg pra ler só a janela [de, de+dur]."""
    return ["-ss", f"{de:.3f}", "-t", f"{dur:.3f}", "-i", str(video)]


def diferencas(video, de, dur):
    """Mudança média entre quadros seguidos (0 = igual, 1 = tudo diferente). difs[i] acontece em (i+1)/FPS."""
    cmd = ["ffmpeg", "-v", "error", *entrada(video, de, dur), "-an", "-vf",
           f"fps={FPS_ANALISE},scale={LARG}:{ALT},format=gray", "-f", "rawvideo", "-"]
    tam = LARG * ALT
    difs, ant = [], None
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as p:
        while True:
            buf = p.stdout.read(tam)
            if len(buf) < tam:
                break
            q = (np.frombuffer(buf, np.uint8).astype(np.float32)
                 .reshape(ALT // BLOCO, BLOCO, LARG // BLOCO, BLOCO).mean(axis=(1, 3)))
            if ant is not None:
                difs.append(float(np.mean(np.abs(q - ant)) / 255.0))
            ant = q
    return np.array(difs)


def achar_trocas(difs):
    trocas = []
    for i, d in enumerate(difs):
        if d < LIMIAR_TROCA or d < difs[max(0, i - 3):i + 4].max():
            continue
        viz = np.concatenate([difs[max(0, i - VIZINHOS):i], difs[i + 1:i + VIZINHOS + 1]])
        if d < RAZAO_TROCA * max(float(np.median(viz)) if len(viz) else 0.0, 0.003):
            continue
        t = round((i + 1) / FPS_ANALISE, 2)
        if t < INTERVALO_MIN or (trocas and t - trocas[-1][0] < INTERVALO_MIN):
            continue
        trocas.append((t, round(d, 4)))
    return trocas


def ritmo(difs, dur, de):
    trocas = achar_trocas(difs)
    tempos = [t for t, _ in trocas]
    bordas = [0.0] + tempos + [dur]
    planos = [round(b - a, 2) for a, b in zip(bordas, bordas[1:]) if b - a > 0.05]
    por_seg = [round(float(np.mean(difs[s * FPS_ANALISE:(s + 1) * FPS_ANALISE])), 4)
               for s in range(math.ceil(len(difs) / FPS_ANALISE))]
    terco = dur / 3 if dur else 1

    def taxa(a, b):
        return round(sum(a <= t < b for t in tempos) / max(b - a, 0.01), 2)

    return {
        "trocas": len(tempos),
        "trocas_por_seg": round(len(tempos) / dur, 2) if dur else 0,
        "plano_mediano_s": round(float(np.median(planos)), 2) if planos else dur,
        "maior_plano_s": max(planos) if planos else dur,
        "primeira_troca_s": tempos[0] if tempos else None,
        "trocas_0_3s": sum(t < 3 for t in tempos),
        "trocas_por_seg_fase": {"inicio": taxa(0, terco), "meio": taxa(terco, 2 * terco), "fim": taxa(2 * terco, dur)},
        "tela_parada_pct": round(sum(e < LIMIAR_PARADA for e in por_seg) / len(por_seg), 2) if por_seg else 0,
        "movimento_por_seg": por_seg,
        "trocas_detalhe": [(round(t + de, 2), d) for t, d in trocas],
        "planos_duracao": planos,
    }


def fala(video, de, dur, idioma, modelo, vocab):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("aviso: faster-whisper não instalado, pulei a fala (pip install faster-whisper)", file=sys.stderr)
        return None
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "fala.wav"
        rodar(["ffmpeg", "-v", "error", "-y", *entrada(video, de, dur), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
        m = WhisperModel(modelo, device="cpu", compute_type="int8")
        segs, info = m.transcribe(str(wav), language=idioma, word_timestamps=True, beam_size=5,
                                  condition_on_previous_text=False, vad_filter=False, initial_prompt=vocab)
        segs = list(segs)
    pal = [w for s in segs for w in (s.words or []) if w.word.strip()]
    if not pal:
        return {"idioma": info.language, "palavras": 0, "segmentos": []}
    ini, fim = pal[0].start, pal[-1].end
    blocos, pausas = [[pal[0].start, pal[0].end]], []
    for a, b in zip(pal, pal[1:]):
        buraco = b.start - a.end
        if buraco >= 0.5:
            pausas.append([round(a.end + de, 2), round(buraco, 2)])
        if buraco <= FOLGA_FALA:
            blocos[-1][1] = b.end
        else:
            blocos.append([b.start, b.end])
    com_voz = sum(b - a for a, b in blocos)

    def ate(seg):
        return " ".join(w.word.strip() for w in pal if w.start < seg)

    return {
        "idioma": info.language,
        "primeira_palavra_s": round(ini, 2),
        "ultima_palavra_s": round(fim, 2),
        "palavras": len(pal),
        "palavras_por_seg": round(len(pal) / max(fim - ini, 0.1), 2),
        "palavras_por_seg_0_3s": round(sum(w.start < 3 for w in pal) / 3, 2),
        "tempo_com_voz_s": round(com_voz, 2),
        "voz_pct": round(com_voz / dur, 2) if dur else None,
        "pausas_0_5s_ou_mais": pausas,
        "gancho_3s": ate(3.0),
        "gancho_5s": ate(5.0),
        "segmentos": [{"ini": round(s.start + de, 2), "fim": round(s.end + de, 2), "texto": s.text.strip()}
                      for s in segs],
    }


def folhas(video, saida, de, dur):
    """gancho.jpg + folhas de quadros. Devolve o passo (s) entre quadros das folhas."""
    base = ["ffmpeg", "-v", "error", "-y"]
    rodar(base + [*entrada(video, de, min(3, dur)), "-an", "-vf",
                  "fps=4,scale=240:-2,tile=6x2:padding=4:color=white", "-frames:v", "1", "-q:v", "3",
                  str(saida / "gancho.jpg")])
    for nome, t in (("quadro_00.jpg", 0.05), ("quadro_meio.jpg", dur / 2)):
        rodar(base + ["-ss", f"{de + min(t, max(dur - 0.1, 0)):.3f}", "-i", str(video), "-an", "-frames:v", "1",
                      "-vf", "scale=540:-2", "-q:v", "3", str(saida / nome)])
    passo = max(1, math.ceil(dur / (24 * MAX_FOLHAS)))
    janela = 24 * passo
    for k in range(math.ceil(max(dur, 1) / janela)):
        rodar(base + [*entrada(video, de + k * janela, min(janela, dur - k * janela)), "-an", "-vf",
                      f"fps=1/{passo},scale=180:-2,tile=8x3:padding=4:color=white", "-frames:v", "1", "-q:v", "4",
                      str(saida / f"segundos_{k + 1:02d}.jpg")])
    return passo


def mmss(s):
    return f"{int(s // 60)}:{s % 60:04.1f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("saida")
    ap.add_argument("--idioma", default=None, help="pt, en, es… (vazio = detectar)")
    ap.add_argument("--modelo", default="small", help="modelo do faster-whisper")
    ap.add_argument("--sem-fala", action="store_true")
    ap.add_argument("--de", type=float, default=0.0, help="começa a medir neste segundo")
    ap.add_argument("--ate", type=float, default=None, help="para de medir neste segundo")
    ap.add_argument("--vocab", default=None, help="nomes que aparecem na fala, separados por vírgula")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    video, saida = Path(a.video), Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    m = {"arquivo": video.name, **probe(video)}
    de = max(0.0, a.de)
    fim = min(a.ate, m["duracao_video"]) if a.ate else m["duracao_video"]
    dur = round(fim - de, 2)
    if dur <= 0:
        raise SystemExit("janela vazia: confira --de e --ate")
    m["janela"] = [de, round(fim, 2)]
    m["duracao"] = dur
    m["ritmo"] = ritmo(diferencas(video, de, dur), dur, de)
    m["fala"] = None if a.sem_fala or not m["tem_audio"] else fala(video, de, dur, a.idioma, a.modelo, a.vocab)
    m["folhas_passo_s"] = folhas(video, saida, de, dur)

    (saida / "metricas.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    linhas = [f"# Transcrição: {video.name}", ""]
    for s in (m["fala"] or {}).get("segmentos", []):
        linhas.append(f"**[{mmss(s['ini'])}–{mmss(s['fim'])}]** {s['texto']}  ")
    if len(linhas) == 2:
        linhas.append("(sem fala transcrita)")
    (saida / "transcricao.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    r, f = m["ritmo"], m["fala"] or {}
    print(f"{video.name} [{de:.0f}–{fim:.0f}s]: {r['trocas_por_seg']} trocas/s · plano {r['plano_mediano_s']}s · "
          f"{r['trocas_0_3s']} trocas em 0–3s · tela parada {r['tela_parada_pct']:.0%} · "
          f"{f.get('palavras_por_seg', '-')} palavras/s · voz {f.get('voz_pct', '-')}")


if __name__ == "__main__":
    main()
