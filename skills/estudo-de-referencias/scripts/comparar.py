"""Junta as métricas de todos os vídeos analisados numa tabela comparativa.

Uso:
  python comparar.py <pasta_analise> [--numeros dados/numeros.tsv] [--perfis dados/perfis.tsv] [--saida dados/comparativo]

<pasta_analise>/<perfil>/<video>/metricas.json vêm do analisar_video.py.
--numeros (opcional): TSV com as colunas `perfil` e `video` e qualquer número que a pessoa tiver
  (views, curtidas, comentarios, salvamentos, compartilhamentos, seguidores_ganhos, nao_seguidores_pct).
  Números públicos das referências e insights do perfil da pessoa entram aqui.
--perfis (opcional): TSV com a coluna `perfil` e `seguidores` (e o que mais quiser, como plataforma e idioma).

Gera <saida>.md (medianas por perfil lado a lado + tabela por vídeo) e <saida>.tsv (tudo junto).
"""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

NUMEROS = ["views", "curtidas", "comentarios", "salvamentos", "compartilhamentos", "seguidores_ganhos",
           "nao_seguidores_pct"]


def num(v):
    """Aceita 300000, 1.700, 49 mil, 1,3 mi, 2.1M, 12k, 4,5%."""
    if v is None:
        return None
    s = str(v).strip().lower().replace("%", "").replace(" ", "")
    mult = 1
    for suf, fator in (("mil", 1e3), ("mi", 1e6), ("m", 1e6), ("k", 1e3)):
        if s.endswith(suf):
            s, mult = s[: -len(suf)], fator
            break
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif s.count(".") == 1 and len(s.split(".")[1]) == 3 and mult == 1:
        s = s.replace(".", "")  # 1.700 = mil e setecentos
    try:
        return float(s) * mult
    except ValueError:
        return None


def br(v, casas=2):
    if v is None:
        return "–"
    return f"{v:.{casas}f}".replace(".", ",")


def pct(v):
    return "–" if v is None else f"{round(v * 100)}%"


def grande(v):
    if v is None:
        return "–"
    if v >= 1e6:
        return br(v / 1e6, 1) + " mi"
    if v >= 1e3:
        return f"{round(v / 1e3)} mil"
    return str(int(v))


def mediana(vals):
    vals = [v for v in vals if v is not None]
    return statistics.median(vals) if vals else None


def ler_tsv(caminho, chave):
    if not caminho or not Path(caminho).exists():
        return {}
    with open(caminho, encoding="utf-8") as f:
        return {tuple(r[k] for k in chave): r for r in csv.DictReader(f, delimiter="\t")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("analise")
    ap.add_argument("--numeros")
    ap.add_argument("--perfis")
    ap.add_argument("--saida", default="dados/comparativo")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    extras = ler_tsv(a.numeros, ("perfil", "video"))
    perfis_info = ler_tsv(a.perfis, ("perfil",))
    linhas = []
    for arq in sorted(Path(a.analise).glob("*/*/metricas.json")):
        m = json.loads(arq.read_text(encoding="utf-8"))
        perfil, video = arq.parent.parent.name, arq.parent.name
        r, f = m["ritmo"], m.get("fala") or {}
        x = extras.get((perfil, video), {})
        linhas.append({
            "perfil": perfil, "video": video, "duracao": m["duracao"],
            "trocas_por_seg": r["trocas_por_seg"], "plano_mediano_s": r["plano_mediano_s"],
            "trocas_0_3s": r["trocas_0_3s"], "tela_parada_pct": r["tela_parada_pct"],
            "primeira_palavra_s": f.get("primeira_palavra_s"), "palavras_por_seg": f.get("palavras_por_seg"),
            "voz_pct": f.get("voz_pct"), "pausas": len(f.get("pausas_0_5s_ou_mais") or []) if f else None,
            **{k: num(x.get(k)) for k in NUMEROS}, "gancho_3s": f.get("gancho_3s", ""),
        })
    if not linhas:
        raise SystemExit(f"nenhum metricas.json em {a.analise}/<perfil>/<video>/")

    saida = Path(a.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    with open(saida.with_suffix(".tsv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]), delimiter="\t")
        w.writeheader()
        w.writerows(linhas)

    perfis = sorted({l["perfil"] for l in linhas})
    por = {p: [l for l in linhas if l["perfil"] == p] for p in perfis}

    def med(p, k):
        return mediana([l[k] for l in por[p]])

    tem = {k: any(l[k] is not None for l in linhas) for k in NUMEROS}
    metricas = [
        ("Seguidores", lambda p: grande(num(perfis_info.get((p,), {}).get("seguidores")))) if perfis_info else None,
        ("Vídeos analisados", lambda p: str(len(por[p]))),
        ("Views (mediana)", lambda p: grande(med(p, "views"))) if tem["views"] else None,
        ("Comentários por vídeo", lambda p: grande(med(p, "comentarios"))) if tem["comentarios"] else None,
        ("Duração", lambda p: f"{round(med(p, 'duracao'))}s"),
        ("Trocas de imagem/s", lambda p: br(med(p, "trocas_por_seg"))),
        ("Plano mediano", lambda p: br(med(p, "plano_mediano_s"), 1) + "s"),
        ("Trocas nos primeiros 3s", lambda p: br(med(p, "trocas_0_3s"), 1)),
        ("Segundos com a tela parada", lambda p: pct(med(p, "tela_parada_pct"))),
        ("Primeira palavra", lambda p: "–" if med(p, "primeira_palavra_s") is None else br(med(p, "primeira_palavra_s"), 1) + "s"),
        ("Palavras/s", lambda p: br(med(p, "palavras_por_seg"), 1)),
        ("Tempo com voz", lambda p: pct(med(p, "voz_pct"))),
        ("Pausas de 0,5s ou mais", lambda p: br(med(p, "pausas"), 0)),
    ]
    metricas = [m for m in metricas if m]

    md = ["# Comparativo", "", "Mediana de cada perfil (medido com `analisar_video.py`).", "",
          "| | " + " | ".join(perfis) + " |", "|---" * (len(perfis) + 1) + "|"]
    md += ["| " + nome + " | " + " | ".join(fn(p) for p in perfis) + " |" for nome, fn in metricas]
    md += ["", "## Vídeo por vídeo", "",
           "| Perfil | Vídeo | Dur. | Views | Trocas/s | Plano | Trocas 0–3s | Tela parada | Palavras/s | Voz | Gancho (3s) |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for l in linhas:
        md.append(f"| {l['perfil']} | {l['video']} | {round(l['duracao'])}s | {grande(l['views'])} | "
                  f"{br(l['trocas_por_seg'])} | {br(l['plano_mediano_s'], 1)}s | {l['trocas_0_3s']} | "
                  f"{pct(l['tela_parada_pct'])} | {br(l['palavras_por_seg'], 1)} | {pct(l['voz_pct'])} | "
                  f"{(l['gancho_3s'] or '').replace('|', '/')} |")
    saida.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:len(metricas) + 6]))


if __name__ == "__main__":
    main()
