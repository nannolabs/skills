// Gera .claude-plugin/marketplace.json e recusa texto de skill alterado sem versão nova. Uso: node montar.mjs
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs'

const ler = (p) => JSON.parse(readFileSync(p, 'utf8'))
const git = (...a) => {
  try {
    return execFileSync('git', a, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] })
  } catch {
    return ''
  }
}
const erros = []

const nossas = readdirSync('skills').map((nome) => {
  const pasta = `skills/${nome}`
  const m = ler(`${pasta}/nannolabs.json`)
  if (!existsSync(`${pasta}/SKILL.md`)) erros.push(`${nome}: falta o SKILL.md`)
  if (!/^\d+\.\d+$/.test(m.versao)) erros.push(`${nome}: versão precisa ser X.Y`)
  if (m.versoes[0]?.versao !== m.versao) erros.push(`${nome}: a primeira entrada de versoes precisa ser a ${m.versao}`)
  const antes = git('show', `HEAD:${pasta}/nannolabs.json`)
  const mudou = git('status', '--porcelain', '--', pasta, `:!${pasta}/nannolabs.json`)
  if (antes && mudou && JSON.parse(antes).versao === m.versao) erros.push(`${nome}: mudou sem subir a versão`)
  // O plugin do Claude Code pede três números.
  return { name: nome, source: `./${pasta}`, description: m.descricao, version: `${m.versao}.0` }
})

// Skills de outros autores: ficam no repositório deles, travadas num commit que a equipe revisou.
const deFora = ler('terceiros.json').map((t) => {
  if (!/^[0-9a-f]{40}$/.test(t.source?.sha ?? '')) erros.push(`${t.name}: falta o sha do commit revisado`)
  if (!t.author?.name || !t.license) erros.push(`${t.name}: falta autor ou licença`)
  return { ...t, category: 'externa' }
})

if (erros.length) {
  console.error(erros.join('\n'))
  process.exit(1)
}
// Tudo num arquivo só, que a plataforma lê para atualizar a Biblioteca.
const arquivos = (pasta, dentro = '') =>
  readdirSync(`${pasta}/${dentro}`, { withFileTypes: true }).flatMap((e) => {
    const caminho = dentro + e.name
    if (e.name.startsWith('.') || e.name === '__pycache__') return []
    return e.isDirectory() ? arquivos(pasta, `${caminho}/`) : [caminho]
  })
const texto = (p) => readFileSync(p, 'utf8').replace(/\r\n/g, '\n')
const catalogo = readdirSync('skills').map((nome) => {
  const pasta = `skills/${nome}`
  return {
    pasta: nome,
    ...ler(`${pasta}/nannolabs.json`),
    conteudo: texto(`${pasta}/SKILL.md`),
    arquivos: arquivos(pasta)
      .filter((c) => c !== 'SKILL.md' && c !== 'nannolabs.json')
      .sort()
      .map((caminho) => ({ caminho, conteudo: texto(`${pasta}/${caminho}`) })),
  }
})
writeFileSync('catalogo.json', JSON.stringify({ skills: catalogo }) + '\n')

mkdirSync('.claude-plugin', { recursive: true })
writeFileSync(
  '.claude-plugin/marketplace.json',
  JSON.stringify({ name: 'nannolabs', description: 'Skills da comunidade Nannolabs.', owner: { name: 'Nannolabs' }, plugins: [...nossas, ...deFora] }, null, 2) + '\n',
)
console.log(`${nossas.length} skills da Nannolabs e ${deFora.length} de terceiros no catálogo.`)
