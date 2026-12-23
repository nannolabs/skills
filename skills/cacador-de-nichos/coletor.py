"""Coletor do Caçador de Nichos: lê o YouTube com o yt-dlp (como biblioteca), anônimo, sem API e sem login.

Grava na pasta da rodada no mesmo formato que o painel e os papéis usam.

  python coletor.py buscar --pasta <rodada> --entrada <buscas.json> --teto N --id amplo-1 [--origem amplo|fundo]
      buscas.json: [{ "tema", "busca", "inspiradoPor"? }]
      Grava candidatos/<handle>.json e buscas/<id>.json.
  python coletor.py canais --pasta <rodada> --entrada <fila.json> --teto N --id canal-1
      fila.json: [{ "ordem", "tema", "handle", "nome", "link", "titulo", "linkVideo", "views" }]
      Grava canais/<ordem>-<handle>.json.

Critérios: os de <rodada>/rodada.json ("criterios"). Cada pedido HTTP conta uma página (teto do comando
e conta do dia em _paginas-<data>.json). Espera de 1,5 a 3 s entre pedidos. Cache: busca 3 dias, canal 1 dia.
Aviso de robô ou 429: para na hora, grava o que tem e sai com código 3. Nunca contorna.
"""
import argparse, base64, json, os, random, re, statistics, sys, time, urllib.parse
from datetime import datetime

try:
    import yt_dlp
except ImportError:
    print('yt-dlp não encontrado. Instale com: python -m pip install yt-dlp (ou rode a skill com --navegador).', file=sys.stderr)
    sys.exit(2)

# "mais vistos" + "este mês" + "vídeo" (protobuf 08 03 12 04 08 04 10 01 em base64).
SP = urllib.parse.quote(base64.b64encode(bytes([8, 3, 0x12, 4, 8, 4, 0x10, 1])).decode())
DESCARTE = re.compile(r'full movie|full film|\bepisode\b|\bep\.? ?\d|short film|\btrailer\b|#shorts|\breacts?\b|reaction|podcast|\bsrs #|\bfull documentary\b|\bcompilation\b|\bmovie explained\b|\bfilm explained\b', re.I)
CRIT_PADRAO = {'inscritos': 100000, 'dias': 30, 'views': 100000, 'vezes': 10, 'duracaoMinSeg': 180,
               'comparar': 30, 'canalDias': 60, 'andaMediana': 5000, 'andaVideo': 20000}


def agora():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def ler(p, d=None):
    try:
        with open(p, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return d


def gravar(p, o):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
    os.replace(tmp, p)


class Parar(Exception):
    pass


class Contador:
    def __init__(self, pasta, teto, ident, papel):
        self.pasta, self.teto, self.id, self.papel = pasta, teto, ident, papel
        self.paginas, self.parada = 0, None
        raiz = os.path.dirname(pasta)
        self.cache = os.path.join(raiz, '_cache')
        os.makedirs(self.cache, exist_ok=True)
        self.dia_f = os.path.join(raiz, '_paginas-%s.json' % datetime.now().strftime('%Y-%m-%d'))
        self.estado('trabalhando', 'começando')

    def estado(self, status, passo, resumo=None, tema=None):
        gravar(os.path.join(self.pasta, 'agentes', self.id + '.json'),
               {'id': self.id, 'papel': self.papel, 'motor': 'yt-dlp', 'status': status, 'passo': passo, 'tema': tema,
                'paginas': self.paginas, 'teto': self.teto, 'parada': self.parada, 'resumo': resumo, 'atualizadoEm': agora()})

    def pedido(self):
        if self.paginas >= self.teto:
            self.parada = self.parada or None
            raise Parar('teto')
        time.sleep(random.uniform(1.5, 3))
        self.paginas += 1
        dia = ler(self.dia_f, {'paginas': 0})
        dia['paginas'] = dia.get('paginas', 0) + 1
        gravar(self.dia_f, dia)


def ydl(cont, extra, **o):
    class Y(yt_dlp.YoutubeDL):
        def urlopen(self, req):
            cont.pedido()
            return super().urlopen(req)
    opts = dict(quiet=True, no_warnings=True, skip_download=True, extract_flat=True, extractor_args=extra,
                socket_timeout=25, retries=0, extractor_retries=0)
    opts.update(o)
    return Y(opts)


def freio(cont, e):
    s = str(e).lower()
    if '429' in s or 'not a bot' in s or 'sign in to confirm' in s or 'captcha' in s:
        cont.parada = 'aviso de robô ou 429: ' + str(e)[:160]
        return True
    return False


def fresco(p, dias):
    return os.path.exists(p) and time.time() - os.path.getmtime(p) < dias * 86400


def slug(s):
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', s or '')[:80]


def handle_de(e):
    h = e.get('uploader_id') or ''
    if h.startswith('@'):
        return h[1:]
    m = re.search(r'/@([^/?#]+)', e.get('channel_url') or e.get('uploader_url') or '')
    return urllib.parse.unquote(m.group(1)) if m else (e.get('channel_id') or '')


def num(n):
    return '{:,}'.format(int(n)).replace(',', '.') if isinstance(n, (int, float)) else str(n)


# ---------------------------------------------------------------- buscar

def resolver(cont, nome):
    """Vídeo em colaboração ("Canal X and 5 more") vem da busca sem @ nem id do canal.
    Acha o canal pelo nome numa busca de canais (1 página, cache de 30 dias). Sem nome igual, devolve ''."""
    nome = re.sub(r'\s+and \d+ more$', '', nome or '').strip()
    if not nome:
        return ''
    cf = os.path.join(cont.cache, 'nome_' + slug(nome) + '.json')
    if fresco(cf, 30):
        return (ler(cf, {}) or {}).get('handle', '')
    url = 'https://www.youtube.com/results?search_query=%s&sp=EgIQAg%%3D%%3D' % urllib.parse.quote_plus(nome)
    info = ydl(cont, {'youtubetab': {'skip': ['webpage']}}, playlistend=5).extract_info(url, download=False)
    h = ''
    for e in info.get('entries') or []:
        if (e.get('channel') or e.get('title') or '').strip().lower() == nome.lower():
            h = (e.get('uploader_id') or '').lstrip('@') or e.get('channel_id') or e.get('id') or ''
            break
    gravar(cf, {'nome': nome, 'handle': h})
    return h


def buscar(a, crit):
    cont = Contador(a.pasta, a.teto, a.id, a.origem)
    buscas = ler(a.entrada, [])
    vistos = {os.path.splitext(f)[0].lower() for f in os.listdir(os.path.join(a.pasta, 'candidatos'))} if os.path.isdir(os.path.join(a.pasta, 'candidatos')) else set()
    vistos |= {h.lower().lstrip('@') for h in (a.ja_vistos or [])}
    log, magras, novos, lidas = [], 0, 0, []
    # 1) Todas as buscas primeiro (1 página cada), para o teto nunca cortar busca por causa de colaboração.
    for b in buscas:
        q, tema = b['busca'], b.get('tema')
        cf = os.path.join(cont.cache, 'busca_' + slug(q) + '.json')
        url = 'https://www.youtube.com/results?search_query=%s&sp=%s' % (urllib.parse.quote_plus(q), SP)
        cont.estado('trabalhando', 'buscando "%s"' % q, tema=tema)
        if fresco(cf, 3):
            res = ler(cf, [])
        else:
            try:
                info = ydl(cont, {'youtubetab': {'skip': ['webpage']}}, playlistend=20).extract_info(url, download=False)
            except Parar:
                break
            except Exception as e:
                if freio(cont, e):
                    break
                log.append({'tema': tema, 'busca': q, 'url': url, 'erro': str(e)[:160]})
                continue
            res = [dict(id=e.get('id'), titulo=e.get('title'), views=e.get('view_count'), duracao=e.get('duration'),
                        canal=e.get('channel') or e.get('uploader'), handle=handle_de(e), verificado=bool(e.get('channel_is_verified')),
                        live=e.get('live_status')) for e in (info.get('entries') or []) if e.get('id')]
            if res and not any(r['handle'] or r['views'] for r in res):
                cont.parada = 'busca voltou sem canal nem views (o YouTube freando)'
                break
            gravar(cf, res)
        if len(res) < 5 and len(q.split()) <= 6:
            magras += 1
            if magras >= 3:
                cont.parada = 'três buscas curtas magras seguidas (freio)'
                break
        else:
            magras = 0
        lidas.append((b, q, tema, url, res))
    # 2) Vídeos em colaboração (sem @ na busca): acha o canal com as páginas que sobraram, do mais visto ao menos visto.
    pend = sorted((r for _, _, _, _, res in lidas for r in res
                   if not r.get('handle') and (r.get('duracao') or 0) >= crit['duracaoMinSeg'] and (r.get('views') or 0) >= crit['views']
                   and not DESCARTE.search(r.get('titulo') or '') and not r.get('verificado')),
                  key=lambda r: -(r.get('views') or 0))
    nomes = {}
    for r in pend:
        k = r.get('canal') or ''
        if k not in nomes and not cont.parada:
            cont.estado('trabalhando', 'achando o canal de "%s" (colaboração)' % k)
            try:
                nomes[k] = resolver(cont, k)
            except Parar:
                nomes[k] = None
            except Exception as e:
                nomes[k] = None
                freio(cont, e)  # aviso de robô: marca a parada e as próximas colaborações ficam sem página.
        r['handle'] = nomes.get(k) or ''
        if nomes.get(k) is None:
            r['semPagina'] = True
    # 3) Candidatos de cada busca.
    for b, q, tema, url, res in lidas:
        n, desc = 0, []
        for r in res:
            v, d = r.get('views') or 0, r.get('duracao') or 0
            if d < crit['duracaoMinSeg'] or v < crit['views']:
                continue
            if not r.get('handle') and not r.get('verificado') and not DESCARTE.search(r.get('titulo') or ''):
                desc.append({'titulo': r['titulo'], 'canal': r['canal'], 'motivo': 'colaboração: o teto acabou antes de achar o canal' if r.get('semPagina') else 'canal sem endereço na busca (colaboração)'})
                continue
            if DESCARTE.search(r.get('titulo') or ''):
                desc.append({'titulo': r['titulo'], 'canal': r['canal'], 'motivo': 'formato fora (filme, episódio, react, podcast...)'})
                continue
            if r.get('verificado'):
                desc.append({'titulo': r['titulo'], 'canal': r['canal'], 'motivo': 'canal verificado (grande)'})
                continue
            h = r['handle']
            arq = os.path.join(a.pasta, 'candidatos', slug(h) + '.json')
            velho = ler(arq)
            if velho and (velho.get('views') or 0) >= v:
                continue
            if not velho and h.lower() in vistos:
                continue
            link = 'https://www.youtube.com/@' + h if not h.startswith('UC') else 'https://www.youtube.com/channel/' + h
            cand = {'tema': tema, 'handle': h, 'nome': r['canal'], 'link': link, 'titulo': r['titulo'],
                    'linkVideo': 'https://www.youtube.com/watch?v=' + r['id'], 'views': v, 'idade': None,
                    'duracao': d, 'busca': q, 'origem': (velho or {}).get('origem', a.origem)}
            if b.get('inspiradoPor'):
                cand['inspiradoPor'] = b['inspiradoPor']
            gravar(arq, cand)
            n += 1 if not velho else 0
        novos += n
        log.append({'tema': tema, 'busca': q, 'filtro': 'mais vistos do mês, vídeo', 'url': url, 'lidos': len(res),
                    'candidatos': n, 'descartadosNaBusca': desc})
    gravar(os.path.join(a.pasta, 'buscas', a.id + '.json'), log)
    resumo = '%d buscas, %d candidatos novos, %d páginas' % (len(log), novos, cont.paginas)
    cont.estado('parou' if cont.parada else 'terminou', 'fim', resumo)
    print(json.dumps({'buscas': len(log), 'candidatosNovos': novos, 'paginas': cont.paginas, 'parada': cont.parada}, ensure_ascii=False))
    return 3 if cont.parada else 0


# ---------------------------------------------------------------- canais

def sem_views(vids):
    # Às vezes o YouTube devolve a aba sem a contagem de views (vem 0 ou nada em quase todos os vídeos).
    longos = [v for v in vids if v['duracao'] >= 180]
    return len(longos) >= 3 and sum(1 for v in longos if not v['views']) > len(longos) / 2


def inscritos_do_cabecalho(dados):
    """O yt-dlp (até a 2026.12.12) não acha mais os inscritos: no cabeçalho novo eles vêm no texto de
    acessibilidade ("5.01 thousand subscribers, 19 videos"). None quando o canal esconde ou o texto muda."""
    texto = json.dumps((dados or {}).get('header') or {}, ensure_ascii=False)
    m = re.search(r'"(?:accessibilityLabel|content)": "([\d.,]+)\s*(thousand|million|billion|K|M|B)? subscribers?\b', texto, re.I)
    if not m:
        return None
    escala = {'t': 1e3, 'k': 1e3, 'm': 1e6, 'b': 1e9}.get((m.group(2) or '')[:1].lower(), 1)
    return int(round(float(m.group(1).replace(',', '')) * escala))


def ler_aba(cont, link, n):
    url = link.rstrip('/') + '/videos'
    hoje = datetime.now()
    lidos = []
    for args in ({'approximate_date': ['']}, {'approximate_date': [''], 'skip': ['webpage']}):
        y = ydl(cont, {'youtubetab': args}, playlistend=n)
        aba = y.get_info_extractor('YoutubeTab')
        original = aba.extract_yt_initial_data

        def guarda(*a, _original=original, **k):
            dados = _original(*a, **k)
            lidos.append(inscritos_do_cabecalho(dados))
            return dados
        aba.extract_yt_initial_data = guarda
        info = y.extract_info(url, download=False)
        vids = []
        for e in info.get('entries') or []:
            ts = e.get('timestamp')
            vids.append({'titulo': e.get('title'), 'id': e.get('id'), 'views': e.get('view_count') or 0,
                         'duracao': e.get('duration') or 0, 'dias': (hoje - datetime.fromtimestamp(ts)).days if ts else None})
        if not sem_views(vids):
            break
        time.sleep(random.uniform(2, 4))  # Lê de novo por outro caminho antes de concluir que não tem views.
    info['semViews'] = sem_views(vids)
    if info.get('channel_follower_count') is None:
        info['channel_follower_count'] = next((i for i in lidos if i is not None), None)
    return info, vids


def julgar(c, info, vids, cheia, crit):
    insc = info.get('channel_follower_count')
    longos = [v for v in vids if v['duracao'] >= crit['duracaoMinSeg']]
    dias_l = [v['dias'] for v in longos if v['dias'] is not None]
    velho = max(dias_l) if dias_l else None
    provado = velho is not None and not cheia
    novo = provado and velho <= crit['canalDias']
    tabela = sorted(longos[:crit['comparar']], key=lambda v: -v['views'])
    cands = []
    for v in tabela:
        if v['views'] < crit['views'] or (v['dias'] is not None and v['dias'] > crit['dias']):
            continue
        outros = [x['views'] for x in tabela if x is not v]
        med = statistics.median(outros) if outros else 0
        cands.append({**v, 'mediana': med, 'vezes': round(v['views'] / med, 1) if med else None})
    todos = [x['views'] for x in tabela]
    med_canal = statistics.median(todos) if todos else 0
    maior = tabela[0] if tabela else None
    base = {'tema': c.get('tema'), 'ordem': c.get('ordem'), 'nome': info.get('channel') or c.get('nome'), 'link': c.get('link'),
            'canalId': info.get('channel_id'), 'handle': info.get('uploader_id'), 'inscritos': insc, 'diasCanal': velho, 'idadeCanal': ('%d dias' % velho) + ('' if provado else ' ou mais') if velho is not None else None,
            'entrouEm': None, 'origem': c.get('origem'), 'motor': 'yt-dlp',
            'videos': [{'titulo': v['titulo'], 'linkVideo': 'https://www.youtube.com/watch?v=' + v['id'] if v.get('id') else None, 'duracao': v['duracao'], 'views': v['views'], 'idade': v['dias']} for v in tabela]}
    melhor = max(cands, key=lambda x: (x['vezes'] or 0, x['views'])) if cands else maior

    def com(res, motivo, v=melhor):
        o = dict(base, resultado=res, motivo=motivo)
        if v:
            o.update(titulo=v['titulo'], linkVideo='https://www.youtube.com/watch?v=' + v['id'], views=v['views'],
                     mediana=v.get('mediana', med_canal), vezes=v.get('vezes'), idade=v['dias'])
        o['outros'] = [{'titulo': x['titulo'], 'linkVideo': 'https://www.youtube.com/watch?v=' + x['id'], 'views': x['views'],
                        'mediana': x['mediana'], 'vezes': x['vezes'], 'idade': x['dias']}
                       for x in cands if x is not v and (x['vezes'] or 0) >= crit['vezes']]
        return o

    if insc is not None and insc > crit['inscritos']:
        return com('descartado', 'canal grande: %s inscritos' % num(insc))
    if not longos:
        return com('descartado', 'nenhum vídeo longo na aba')
    if velho is not None and velho > 2 * crit['canalDias'] and provado:
        return com('descartado', 'canal com %d dias' % velho)
    if cheia and velho is not None and velho > 2 * crit['canalDias']:
        return com('descartado', 'canal com mais de %d dias' % velho)
    if info.get('semViews') and not cands:
        vb = c.get('views') or 0
        return com('quase', 'o YouTube não mostrou as views da aba deste canal; o vídeo da busca tem %s views. Confira o canal.' % num(vb),
                   {'titulo': c.get('titulo'), 'id': (c.get('linkVideo') or '').split('v=')[-1], 'views': vb, 'dias': None})
    out = [x for x in cands if (x['vezes'] or 0) >= crit['vezes']]
    sem_insc = 'o YouTube não mostrou os inscritos; confira se o canal é pequeno'
    anda = med_canal >= crit['andaMediana'] or (maior and maior['views'] >= crit['andaVideo'])
    if out and insc is None:
        return com('quase', sem_insc, max(out, key=lambda x: x['vezes']))
    if out and novo:
        return com('outlier', '%s× a mediana, canal com %d dias' % (num(out[0]['vezes']), velho), max(out, key=lambda x: x['vezes']))
    if out:
        motivo = 'idade do canal não provada (a aba tem 30 vídeos ou mais)' if not provado else 'canal com %d dias' % velho
        return com('quase', motivo, max(out, key=lambda x: x['vezes']))
    if novo and anda and insc is None:
        return com('quase', sem_insc, maior)
    if novo and anda:
        return com('anda', 'canal novo (%d dias) que anda: mediana %s, maior vídeo %s' % (velho, num(med_canal), num(maior['views'])), maior)
    if anda and not provado:
        return com('quase', 'anda (mediana %s), mas a idade do canal não foi provada' % num(med_canal), maior)
    if not cands:
        return com('descartado', 'nenhum vídeo com %s+ nos últimos %d dias; maior: %s' % (num(crit['views']), crit['dias'], num(maior['views']) if maior else '0'))
    return com('descartado', 'salto pequeno: %s× a mediana' % num(melhor.get('vezes')) if melhor else 'sem dado')


def canais(a, crit):
    cont = Contador(a.pasta, a.teto, a.id, 'canal')
    fila = ler(a.entrada, [])
    contas = {}
    for c in fila:
        h = c.get('handle') or ''
        link = c.get('link') or ('https://www.youtube.com/@' + h)
        c['link'] = link
        cont.estado('trabalhando', 'lendo @%s' % h, tema=c.get('tema'))
        cf = os.path.join(cont.cache, 'canal_' + slug(h) + '.json')
        try:
            if fresco(cf, 1) and not sem_views((ler(cf) or {}).get('vids') or []):
                guardado = ler(cf)
                info, vids, cheia = guardado['info'], guardado['vids'], guardado['cheia']
            else:
                info, vids = ler_aba(cont, link, 30)
                cheia = len(vids) >= 30
                if cheia:
                    longos = [v['dias'] for v in vids if v['duracao'] >= crit['duracaoMinSeg'] and v['dias'] is not None]
                    # Aba cheia e o mais antigo lido ainda é novo: pode ser canal que posta todo dia. Lê mais um pouco.
                    if longos and max(longos) <= crit['canalDias']:
                        info, vids = ler_aba(cont, link, 90)
                        cheia = len(vids) >= 90
                info = {k: info.get(k) for k in ('channel', 'channel_follower_count', 'channel_id', 'uploader_id', 'semViews')}
                gravar(cf, {'info': info, 'vids': vids, 'cheia': cheia})
        except Parar:
            break
        except Exception as e:
            if freio(cont, e):
                break
            o = {'tema': c.get('tema'), 'ordem': c.get('ordem'), 'nome': c.get('nome'), 'link': link, 'titulo': c.get('titulo'),
                 'linkVideo': c.get('linkVideo'), 'views': c.get('views'), 'resultado': 'descartado', 'motivo': 'erro ao ler: ' + str(e)[:120]}
        else:
            o = julgar(c, info, vids, cheia, crit)
        gravar(os.path.join(a.pasta, 'canais', '%s-%s.json' % (c.get('ordem') or '000', slug(h))), o)
        contas[o['resultado']] = contas.get(o['resultado'], 0) + 1
    resumo = ', '.join('%d %s' % (n, r) for r, n in contas.items()) + ', %d páginas' % cont.paginas
    cont.estado('parou' if cont.parada else 'terminou', 'fim', resumo)
    print(json.dumps({'resultados': contas, 'paginas': cont.paginas, 'parada': cont.parada}, ensure_ascii=False))
    return 3 if cont.parada else 0


def main():
    p = argparse.ArgumentParser()
    p.add_argument('acao', choices=['buscar', 'canais'])
    p.add_argument('--pasta', required=True)
    p.add_argument('--entrada', required=True)
    p.add_argument('--teto', type=int, required=True)
    p.add_argument('--id', required=True)
    p.add_argument('--origem', default='amplo')
    p.add_argument('--ja-vistos', nargs='*')
    a = p.parse_args()
    a.pasta = os.path.abspath(a.pasta)
    crit = dict(CRIT_PADRAO, **((ler(os.path.join(a.pasta, 'rodada.json'), {}) or {}).get('criterios') or {}))
    sys.exit(buscar(a, crit) if a.acao == 'buscar' else canais(a, crit))


if __name__ == '__main__':
    main()
