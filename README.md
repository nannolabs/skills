# Skills da Nannolabs

Uma pasta por skill em `skills/`, cada uma com o `SKILL.md`, os arquivos dela e o `nannolabs.json` (título, descrição, versão e o que mudou). Este repositório é o lugar onde a skill é editada.

## Instalar (Claude Code)

```
/plugin marketplace add nannolabs/skills
/plugin install edicao-de-voz@nannolabs
```

Para atualizar sozinho: `/plugin` > **Marketplaces** > nannolabs > ligar a atualização automática. Na mão: `/plugin marketplace update nannolabs`.

O que você editar dentro da pasta de um plugin não passa para a versão nova.

## Outros agentes

```
npx skills add nannolabs/skills
npx skills update
```

Ainda não testado. Pelo conector da Nannolabs (MCP), sem instalar nada: "use a skill edicao-de-voz da Nannolabs".

## Publicar uma versão nova (equipe)

1. Mude os arquivos da skill.
2. No `nannolabs.json`, suba `versao` (X quando muda o que a skill faz, Y quando só corrige) e ponha a entrada nova no começo de `versoes`.
3. Rode `node montar.mjs`. Ele atualiza o catálogo do Claude Code e o `catalogo.json` (que a plataforma lê), e recusa mudança sem versão nova. Depois do push, a Biblioteca recebe a versão na rodada seguinte, em até meia hora. Skill nova entra despublicada, para a equipe conferir.

## Skills de terceiros

Ficam no repositório do autor, travadas no commit que a equipe leu. Em `terceiros.json`:

```json
[
  {
    "name": "nome-da-skill",
    "description": "Para que serve, em uma frase.",
    "source": { "source": "git-subdir", "url": "https://github.com/autor/repo.git", "path": "skills/nome-da-skill", "sha": "os 40 caracteres do commit revisado" },
    "author": { "name": "Nome do autor" },
    "license": "MIT"
  }
]
```

Antes de pôr ou trocar o `sha`, leia o que a skill manda o agente fazer e os scripts dela: eles rodam no computador do aluno.
