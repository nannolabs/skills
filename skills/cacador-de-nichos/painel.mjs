// Painel local da skill /cacador-de-nichos: serve o template e lê, só para ver, as
// rodadas que os subagentes gravam em resultados-outliers/cacador-de-nichos/<rodada>/.
// Roda em 127.0.0.1, sem dependência, a partir da raiz do projeto.
// Uso: node .claude/skills/cacador-de-nichos/painel.mjs
// (ou o item "cacador-de-nichos" do .claude/launch.json). Porta: config.json ou PORT.
import { createServer } from 'node:http'
import { readFile, readdir } from 'node:fs/promises'
import { dirname, join, relative, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const raiz = process.cwd()
// A pasta da skill é a deste arquivo: funciona onde quer que a skill seja instalada.
const pastaSkill = dirname(fileURLToPath(import.meta.url))
const config = JSON.parse(await readFile(join(pastaSkill, 'config.json'), 'utf8'))
const pastaRodadas = resolve(raiz, config.painel?.pasta ?? 'resultados-outliers/cacador-de-nichos')
const porta = Number(process.env.PORT) || config.painel?.porta || 4377
const ID = /^[a-z0-9][a-z0-9-]{0,120}$/

// O agente reescreve os arquivos enquanto o painel lê: arquivo pela metade vira null.
async function lerJson(caminho) {
  try {
    return JSON.parse(await readFile(caminho, 'utf8'))
  } catch {
    return null
  }
}

async function listarRodadas() {
  let nomes = []
  try {
    nomes = (await readdir(pastaRodadas, { withFileTypes: true })).filter((d) => d.isDirectory()).map((d) => d.name)
  } catch {
    return []
  }
  const lista = []
  for (const id of nomes.filter((n) => ID.test(n))) {
    const r = await lerJson(join(pastaRodadas, id, 'rodada.json'))
    if (r) lista.push({ id, modo: r.modo, temas: (r.temas ?? []).map((t) => t.nome), inicio: r.inicio, status: r.status })
  }
  return lista.sort((a, b) => String(b.inicio ?? '').localeCompare(String(a.inicio ?? '')))
}

// Todos os .json de uma subpasta, em ordem de nome; pasta que não existe vira lista vazia.
async function lerPasta(dir) {
  let nomes = []
  try {
    nomes = (await readdir(dir)).filter((n) => n.endsWith('.json')).sort()
  } catch {
    return []
  }
  const lista = []
  for (const n of nomes) {
    const j = await lerJson(join(dir, n))
    if (j) lista.push(j)
  }
  return lista
}

async function lerRodada(id) {
  const pasta = join(pastaRodadas, id)
  const rodada = await lerJson(join(pasta, 'rodada.json'))
  if (!rodada) return null
  const canais = await lerPasta(join(pasta, 'canais'))
  const agentes = await lerPasta(join(pasta, 'agentes'))
  const candidatos = await lerPasta(join(pasta, 'candidatos'))
  // Aceita lista de buscas ou { tema, buscas: [...] } (o Haiku às vezes grava assim).
  const buscas = (await lerPasta(join(pasta, 'buscas'))).flatMap((x) => (Array.isArray(x) ? x : (x?.buscas ?? []).map((b) => ({ tema: x.tema, ...b }))))
  const temResultado = (await lerJson(join(pasta, 'resultado.json'))) != null
  // Perfil de cada canal (assunto, formato, idioma, facilidade de modelar), escrito pela skill: { "<handle minúsculo>": {...} }.
  const perfis = (await lerJson(join(pasta, 'perfis.json'))) ?? {}
  const pastaRelativa = relative(raiz, pasta).split(sep).join('/')
  return { id, rodada, canais, agentes, candidatos, buscas, perfis, temResultado, pastaRelativa }
}

function responder(res, status, corpo, tipo = 'application/json; charset=utf-8') {
  res.writeHead(status, { 'content-type': tipo, 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' })
  res.end(typeof corpo === 'string' ? corpo : JSON.stringify(corpo))
}

createServer(async (req, res) => {
  try {
    const { pathname } = new URL(req.url ?? '/', 'http://x')
    if (req.method !== 'GET') return responder(res, 405, { erro: 'só leitura' })
    if (pathname === '/') return responder(res, 200, await readFile(join(pastaSkill, 'painel.html'), 'utf8'), 'text/html; charset=utf-8')
    if (pathname === '/api/config') return responder(res, 200, { criterios: config.criterios, tetos: config.tetos })
    if (pathname === '/api/rodadas') return responder(res, 200, await listarRodadas())
    const rs = /^\/api\/resultado\/([^/]+)$/.exec(pathname)
    if (rs && ID.test(rs[1])) {
      const r = await lerJson(join(pastaRodadas, rs[1], 'resultado.json'))
      return r ? responder(res, 200, JSON.stringify(r, null, 2)) : responder(res, 404, { erro: 'sem resultado ainda' })
    }
    const m = /^\/api\/rodada\/([^/]+)$/.exec(pathname)
    if (m && ID.test(m[1])) {
      const r = await lerRodada(m[1])
      return r ? responder(res, 200, r) : responder(res, 404, { erro: 'rodada não encontrada' })
    }
    responder(res, 404, { erro: 'não existe' })
  } catch (e) {
    responder(res, 500, { erro: String(e?.message ?? e) })
  }
}).listen(porta, '127.0.0.1', () => {
  console.log(`Painel do Caçador de Nichos em http://127.0.0.1:${porta} (lendo ${pastaRodadas})`)
})
