"""Procura videos que estouraram em canais pequenos. Precisa de Python e do yt-dlp (pip install yt-dlp).

Buscar:       python outliers.py --saida PASTA --idioma pt --busca "termo 1" --busca "termo 2"
Transcricao:  python outliers.py --saida PASTA --idioma pt --transcricao ID_DO_VIDEO
"""
import argparse, concurrent.futures as cf, datetime as dt, json, re, statistics, sys, urllib.parse, urllib.request
from pathlib import Path

try:
    from yt_dlp import YoutubeDL
except ImportError:
    sys.exit('Falta o yt-dlp. Instale com: python -m pip install -U yt-dlp')

PAIS = {'pt': 'BR', 'en': 'US', 'es': 'MX', 'fr': 'FR', 'de': 'DE', 'it': 'IT', 'ja': 'JP', 'ko': 'KR', 'hi': 'IN'}


class Quieto:
    def debug(self, m): pass
    def info(self, m): pass
    def warning(self, m): pass
    def error(self, m): pass


def ydl(**extra):
    return YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True, 'logger': Quieto(),
                      'socket_timeout': 30, 'ignore_no_formats_error': True, **extra})


def baixar(url):
    req = urllib.request.Request(url, headers={'Accept-Language': 'en-US,en;q=0.9', 'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def texto(x):
    x = x or {}
    return x.get('simpleText') or ''.join(r.get('text', '') for r in x.get('runs', []))


def numero(s):
    """'19K' -> 19000. Devolve None se o texto nao for um numero."""
    m = re.fullmatch(r'([\d.,]+)\s*([KMB]?)', s.strip())
    if not m:
        return None
    return int(round(float(m[1].replace(',', '')) * {'': 1, 'K': 1e3, 'M': 1e6, 'B': 1e9}[m[2]]))


def dados_da_pagina(url):
    html = baixar(url).decode('utf-8', 'replace')
    m = re.search(r'var ytInitialData = (\{.*?\});</script>', html, re.S)
    if not m:
        raise RuntimeError('a pagina veio sem os dados (bloqueio ou o YouTube mudou o formato)')
    return json.loads(m[1])


def todos(o, chave):
    """Todos os valores guardados sob `chave`, em qualquer nivel, na ordem em que aparecem."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == chave:
                yield v
            yield from todos(v, chave)
    elif isinstance(o, list):
        for v in o:
            yield from todos(v, chave)


def filtros_da_busca(dias):
    """Dois filtros da propria pagina de busca: por relevancia e por popularidade, dentro do periodo."""
    periodo = 3 if dias <= 7 else 4 if dias <= 31 else 5 if dias <= 366 else None
    if periodo is None:
        return ['EgIQAQ%3D%3D', 'CAMSAhAB']
    return {3: ['EgQIAxAB', 'CAMSBAgDEAE%3D'], 4: ['EgQIBBAB', 'CAMSBAgEEAE%3D'],
            5: ['EgQIBRAB', 'CAMSBAgFEAE%3D']}[periodo]


def pagina_de_busca(termo, sp, pais):
    """Le a pagina publica de resultados. Os textos vem em ingles para os numeros terem sempre o mesmo formato."""
    q = urllib.parse.urlencode({'search_query': termo, 'hl': 'en', 'gl': pais, 'persist_hl': 1})
    pagina = dados_da_pagina(f'https://www.youtube.com/results?{q}&sp={sp}')
    saida = []
    for v in todos(pagina, 'videoRenderer'):
        views = re.sub(r'\D', '', texto(v.get('viewCountText')).split(' view')[0])
        partes = texto(v.get('lengthText')).split(':')
        seg = 0
        if all(p.isdigit() for p in partes):
            for p in partes:
                seg = seg * 60 + int(p)
        saida.append(dict(id=v.get('videoId'), views=int(views) if views else 0, seg=seg))
    return saida


def idioma_do_video(m):
    if m.get('language'):
        return m['language']
    for k in (m.get('automatic_captions') or {}):
        if k.endswith('-orig'):
            return k[:-5]
    return None


def info_do_video(vid, pronto=None):
    """Pagina do video. Muitas vezes o YouTube responde sem idioma e sem legendas, entao tenta ate 6 vezes."""
    for _ in range(6):
        with ydl() as y:
            m = y.extract_info(f'https://www.youtube.com/watch?v={vid}', download=False)
        if (pronto or idioma_do_video)(m):
            break
    return m


def detalhes(vid):
    m = info_do_video(vid)
    return dict(id=vid, link=f'https://www.youtube.com/watch?v={vid}', titulo=m.get('title'), canal=m.get('channel'),
                canal_id=m.get('channel_id'), data=m.get('upload_date'), seg=int(m.get('duration') or 0),
                views=m.get('view_count') or 0, idioma=idioma_do_video(m), live=m.get('live_status'))


def ler_canal(canal_id):
    """Inscritos e views dos videos longos recentes, lidos da aba Videos do canal (sem Shorts nem lives).
    Nao usar o numero de inscritos do yt-dlp: ele ja leu "19 mil" como 19.
    So a primeira pagina, com ate 30 videos. Os numeros vem arredondados pelo YouTube (ex.: 5.4K)."""
    pagina = dados_da_pagina(f'https://www.youtube.com/channel/{canal_id}/videos?hl=en&gl=US&persist_hl=1')
    inscritos = None
    for s in re.findall(r'"([\d.,]+[KMB]?) subscribers?"', json.dumps(pagina.get('header', {}))):
        inscritos = numero(s)
        break
    videos = {}
    for item in todos(pagina, 'lockupViewModel'):
        textos = [x for x in todos(item, 'content') if isinstance(x, str)]
        for i, x in enumerate(textos):
            if i and x.endswith(' ago'):
                anterior = textos[i - 1].replace(' views', '').replace(' view', '')
                views = 0 if anterior == 'No' else numero(anterior)
                if views is not None and item.get('contentId'):
                    videos[item['contentId']] = views
                break
    if not videos:
        raise RuntimeError('nao consegui ler os videos do canal')
    return inscritos, videos


def tentar(f, *args):
    erro = None
    for _ in range(2):
        try:
            return f(*args), None
        except Exception as e:
            erro = re.sub(r'\x1b\[[0-9;]*m', '', str(e))[:200]
    return None, erro


def quadros(vid, pasta):
    """Tres quadros do meio do video, para a IA olhar se tem apresentador ou se e canal dark."""
    salvos = []
    for k in (1, 2, 3):
        dados, _ = tentar(baixar, f'https://i.ytimg.com/vi/{vid}/hq{k}.jpg')
        if dados:
            p = pasta / f'{vid}_{k}.jpg'
            p.write_bytes(dados)
            salvos.append(str(p))
    return salvos


def transcricao(vid, idioma, pasta):
    m = info_do_video(vid, lambda x: x.get('automatic_captions') or x.get('subtitles'))
    legendas = m.get('automatic_captions') or {}
    manuais = m.get('subtitles') or {}
    original = next((k for k in legendas if k.endswith('-orig')), None)
    lingua = idioma_do_video(m) or idioma
    manual = next((k for k in manuais if lingua and k.split('-')[0] == lingua.split('-')[0]), None)
    fonte = manuais.get(manual) if manual else legendas.get(original)
    if not fonte:
        sys.exit('Este video nao tem legenda no idioma original.')
    url = next((f['url'] for f in fonte if f.get('ext') == 'json3'), None)
    if not url:
        sys.exit('A legenda deste video nao veio em um formato legivel.')
    try:
        with ydl() as y:
            eventos = json.loads(y.urlopen(url).read()).get('events', [])
    except Exception:
        eventos = []
    if not eventos:
        sys.exit('O YouTube nao entregou a legenda deste video (ele vem bloqueando programas). '
                 'Abra o video, use "Mostrar transcricao" na descricao e cole o texto.')
    linhas = []
    for e in eventos:
        t = ''.join(s.get('utf8', '') for s in e.get('segs') or []).replace('\n', ' ').strip()
        if t:
            s = int(e.get('tStartMs', 0) // 1000)
            linhas.append(f'[{s // 60}:{s % 60:02d}] {t}')
    destino = pasta / f'{vid}.txt'
    destino.write_text('\n'.join(linhas), encoding='utf-8')
    print(f"Legenda {'do autor' if manual else 'automatica'} salva em {destino}")


def milhar(n):
    return '?' if n is None else f'{int(round(n)):,}'.replace(',', '.')


def minutos(s):
    return f'{s // 60}:{s % 60:02d}'


def tabela(videos):
    linhas = ['| Vídeo | Canal | Publicado | Duração | Idioma | Views | Inscritos | Normal do canal | Vezes acima |',
              '|---|---|---|---|---|---|---|---|---|']
    for r in videos:
        titulo = (r['titulo'] or '').replace('|', '-').replace('[', '(').replace(']', ')')
        d = r['data']
        normal = f"{milhar(r.get('normal'))} ({r.get('comparados', 0)} vídeos)" if r.get('normal') is not None else 'sem outros vídeos'
        vezes = f"{r['vezes']:.1f}x".replace('.', ',') if r.get('vezes') else '-'
        linhas.append(f"| [{titulo}]({r['link']}) | {(r['canal'] or '').replace('|', '-')} | {d[6:]}/{d[4:6]}/{d[:4]} | "
                      f"{minutos(r['seg'])} | {r['idioma'] or '?'} | {milhar(r['views'])} | {milhar(r['inscritos'])} | {normal} | {vezes} |")
    return '\n'.join(linhas)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = argparse.ArgumentParser()
    a.add_argument('--saida', required=True)
    a.add_argument('--idioma', required=True, help='pt, en, es... ou qualquer')
    a.add_argument('--busca', action='append', default=[])
    a.add_argument('--arquivo-buscas', help='um termo por linha')
    a.add_argument('--transcricao', help='ID do video')
    a.add_argument('--dias', type=int, default=30)
    a.add_argument('--min-views', type=int, default=100000)
    a.add_argument('--max-inscritos', type=int, default=5000)
    a.add_argument('--min-vezes', type=float, default=10)
    a.add_argument('--duracao-min', type=float, default=0, help='minutos')
    a.add_argument('--duracao-max', type=float, default=0, help='minutos; 0 = sem limite')
    o = a.parse_args()
    pasta = Path(o.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    idioma = o.idioma.strip().lower().split('-')[0]
    if o.transcricao:
        return transcricao(o.transcricao, None if idioma == 'qualquer' else idioma, pasta)

    termos = list(o.busca)
    if o.arquivo_buscas:
        termos += [l.strip() for l in Path(o.arquivo_buscas).read_text(encoding='utf-8-sig').splitlines() if l.strip()]
    if not termos:
        sys.exit('Passe pelo menos um --busca.')
    pais = PAIS.get(idioma, 'US')

    # 1. buscas
    paginas = [(t, sp) for t in termos for sp in filtros_da_busca(o.dias)]
    vistos, falhas_busca = {}, []
    with cf.ThreadPoolExecutor(4) as ex:
        for (t, sp), (res, erro) in zip(paginas, ex.map(lambda p: tentar(pagina_de_busca, p[0], p[1], pais), paginas)):
            if erro:
                falhas_busca.append(f'{t}: {erro}')
                continue
            for v in res:
                if v['id']:
                    vistos[v['id']] = v
    if not vistos:
        sys.exit('Nenhuma busca trouxe resultado. Primeiro erro: ' + (falhas_busca[0] if falhas_busca else 'lista vazia'))

    def duracao_ok(s):
        return s > 180 and s >= o.duracao_min * 60 and (not o.duracao_max or s <= o.duracao_max * 60)

    # 2. corte barato com os numeros da busca. seg = 0 e live ou estreia.
    candidatos = [v['id'] for v in vistos.values() if v['views'] >= o.min_views and duracao_ok(v['seg'])]

    # 3. conferir cada candidato na pagina do video
    limite = (dt.date.today() - dt.timedelta(days=o.dias)).strftime('%Y%m%d')
    cortes = dict(data=0, views=0, formato=0, idioma=0, inscritos=0)
    restantes, falhas_video = [], []
    with cf.ThreadPoolExecutor(5) as ex:
        for vid, (r, erro) in zip(candidatos, ex.map(lambda i: tentar(detalhes, i), candidatos)):
            if erro:
                falhas_video.append(f'{vid}: {erro}')
                continue
            if not (r['data'] or '') >= limite:
                cortes['data'] += 1
            elif r['views'] < o.min_views:
                cortes['views'] += 1
            elif r['live'] not in (None, 'not_live') or not duracao_ok(r['seg']):
                cortes['formato'] += 1
            elif idioma != 'qualquer' and r['idioma'] and r['idioma'].split('-')[0].lower() != idioma:
                cortes['idioma'] += 1
            else:
                restantes.append(r)

    # 4. abrir o canal: inscritos e normal. Canal grande so entra se estiver perto do limite (lista "quase").
    ids_canais = sorted({r['canal_id'] for r in restantes})
    with cf.ThreadPoolExecutor(4) as ex:
        canais = dict(zip(ids_canais, ex.map(lambda c: tentar(ler_canal, c), ids_canais)))
    perto = []
    for r in restantes:
        res, erro = canais[r['canal_id']]
        r['inscritos'] = None
        if erro:
            r['erro_canal'] = erro
            falhas_video.append(f"{r['id']} (canal): {erro}")
            perto.append(r)
            continue
        r['inscritos'], videos = res
        if r['inscritos'] is not None and r['inscritos'] > o.max_inscritos:
            cortes['inscritos'] += 1
            if r['inscritos'] > o.max_inscritos * 4:
                continue
        outros = [n for i, n in videos.items() if i != r['id']]
        r['comparados'] = len(outros)
        r['normal'] = statistics.median(outros) if outros else None
        r['vezes'] = round(r['views'] / r['normal'], 1) if r['normal'] else None
        perto.append(r)

    aprovados, conferir, quase = [], [], []
    for r in perto:
        pequeno = r['inscritos'] is not None and r['inscritos'] <= o.max_inscritos
        estourou = r.get('vezes') is not None and r['vezes'] >= o.min_vezes
        motivos = []
        if r.get('erro_canal'):
            motivos.append('não consegui ler o canal')
        else:
            if r['inscritos'] is None:
                motivos.append('inscritos escondidos')
            if r.get('vezes') is None:
                motivos.append('sem outros vídeos para comparar')
        if idioma != 'qualquer' and not r['idioma']:
            motivos.append('idioma não identificado')
        if pequeno and estourou and not motivos:
            aprovados.append(r)
        elif motivos and (pequeno or r['inscritos'] is None) and (estourou or r.get('vezes') is None):
            r['motivo'] = ', '.join(motivos)
            conferir.append(r)
        elif not motivos and estourou and not pequeno:
            r['motivo'] = f"{milhar(r['inscritos'])} inscritos"
            quase.append(r)
        elif not motivos and pequeno and r['vezes'] >= o.min_vezes / 2:
            r['motivo'] = f"só {r['vezes']}x o normal do canal"
            quase.append(r)
    for lista in (aprovados, conferir, quase):
        lista.sort(key=lambda r: r.get('vezes') or 0, reverse=True)
    for r in aprovados + conferir:
        r['quadros'] = quadros(r['id'], pasta)

    # 5. relatorio
    resumo = [
        f"Filtros: últimos {o.dias} dias; pelo menos {milhar(o.min_views)} views; no máximo {milhar(o.max_inscritos)} inscritos; "
        f"pelo menos {o.min_vezes:g}x o normal do canal; idioma: {o.idioma}.",
        f"Buscas: {len(termos)} termos, {len(paginas)} páginas ({len(falhas_busca)} falharam). Vídeos diferentes encontrados: {len(vistos)}. "
        f"Com views e duração suficientes na busca: {len(candidatos)} ({len(falhas_video)} falhas ao conferir).",
        f"Cortados na conferência: {cortes['data']} fora do período, {cortes['views']} com poucas views, {cortes['formato']} live ou duração, "
        f"{cortes['idioma']} outro idioma, {cortes['inscritos']} com inscritos demais.",
    ]
    md = ['# Outliers encontrados', ''] + resumo + ['', f'## Passaram em tudo ({len(aprovados)})', '',
                                                    tabela(aprovados) if aprovados else 'Nenhum vídeo passou em todos os filtros.']
    for nome, lista in (('Falta conferir (não contam como aprovados)', conferir), ('Quase passaram (não contam como aprovados)', quase[:8])):
        if lista:
            md += ['', f'## {nome}', '', tabela(lista), ''] + [f"- {r['canal']}: {r['motivo']}" for r in lista]
    (pasta / 'resultado.md').write_text('\n'.join(md) + '\n', encoding='utf-8')
    (pasta / 'resultado.json').write_text(json.dumps(dict(data=str(dt.date.today()), filtros=vars(o), termos=termos, cortes=cortes,
                                                          aprovados=aprovados, conferir=conferir, quase=quase,
                                                          falhas=falhas_busca + falhas_video), ensure_ascii=False, indent=1), encoding='utf-8')
    print('\n'.join(md))
    if falhas_busca or falhas_video:
        print('\nFalhas (as primeiras):', *(falhas_busca + falhas_video)[:5], sep='\n- ')


if __name__ == '__main__':
    main()
