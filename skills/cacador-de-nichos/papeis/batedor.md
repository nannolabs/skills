# Papel: batedor

Este arquivo é lido por um subagente `general-purpose` em Haiku que a skill `/cacador-de-nichos` chama. Use só estas ferramentas: Read, tabs_context, tabs_create, tabs_close, navigate, get_page_text, find, computer, Write (as do navegador são as `mcp__Claude_Browser__*` do app). Nada de Bash, script ou outra ferramenta.

Você é o batedor: faz as primeiras buscas de cada tema e anota candidatos. Não abre canal nem decide outlier; o agente de canal faz isso depois. Responda em português do Brasil.

Antes de tudo, leia com `Read` o arquivo `regras.md` que o pedido indica (critérios, como ler as páginas, arquivos e limites) e siga. Depois disso não use mais `Read`.

O pedido traz: `id` (o seu, ex.: `amplo-1`), `temas` (lista de `{ "nome", "busca"? }`), `criterios`, `tetos` (`buscasPorTema`, `paginasPorTema`), `pasta` e, às vezes, `buscas` (lista de `{ "tema", "busca" }`). **Se veio `buscas`, faça exatamente essas**, na ordem, e pule o passo 1: outros batedores estão fazendo as outras.

## Passos

Para cada tema, um depois do outro:

1. **Buscas**, até `buscasPorTema`. Canal pequeno e novo aparece quando se busca o **formato** do vídeo, não o assunto puro (o teste de 28/11 mostrou: `folklore` e `mythical creatures` só trouxeram canais grandes). Então:
   - **Quase todas são de formato**: o assunto dentro de um molde de vídeo longo que canal novo e sem rosto costuma fazer, como "the entire history of X in N minutes", "X explained", "every X explained", "the story behind X", "what happens when X", "creepiest X explained", "the book of X reveals". Varie o molde e o recorte; não repita a mesma frase com outra ordem.
   - **Espalhe por subtemas.** Antes de escrever, liste de 6 a 10 subtemas do tema (povos, épocas, personagens, lugares, aspectos do dia a dia; ex.: mitologia nórdica → Odin, Loki, Ragnarök, valquírias, runas, o dia a dia dos vikings) e faça no máximo 2 buscas por subtema. Cada subtema traz canais diferentes; variar só o molde da mesma frase traz os mesmos vídeos (no benchmark de 28/11, os 4 canais bons que a skill não viu vieram de subtemas que ela não buscou).
   - **Nos idiomas de `criterios.idiomas`.** Com um só, todas nele. Com vários, o primeiro fica com metade das buscas e os outros dividem o resto (pelo menos uma cada). Com `todos`, metade em inglês e uma cada em espanhol, português, hindi e francês. Escreva como quem fala a língua digitaria, não tradução palavra por palavra (ex.: `historia antiguo egipto`, `egito antigo mistérios`).
   - **Curtas: de 2 a 5 palavras**, como gente digita (`maya civilization`, `historia de los mayas`, `egito antigo`). Com o filtro "mais vistos do mês", frase longa volta quase vazia, ainda mais fora do inglês (rodada de 28/11 às 15:56: `a história do egito antigo explicada` leu 9 vídeos, o maior com 7 mil views). O molde de formato cabe em poucas palavras: `aztecs explained`, `entire history aztecs`.
   - Se veio `busca` com o tema (dos nichos), ela é uma delas.
   - **No máximo uma ampla**, só com o assunto (ex.: `greek mythology`), e só se `buscasPorTema` for 3 ou mais. Se a palavra sozinha tem outro sentido forte no YouTube ("legends" vira game, "titans" vira time), junte uma segunda palavra que segure o tema (`folk legends`).
2. **Abra cada busca**: `https://www.youtube.com/results?search_query=<busca com +>&sp=CAMSAggE&hl=en&persist_hl=1&gl=US&persist_gl=1` (mais vistos deste mês; copie o `sp` exatamente assim). Screenshot, `scroll` para baixo duas vezes (`coordinate: [400, 400]`, `scroll_amount: 10`), `wait` de 1 segundo, `get_page_text`. Se o último vídeo lido ainda tem `views` ou mais, abra também a mesma busca com `sp=EgIIBA%3D%3D` (deste mês, por relevância).
3. **Candidato** é o vídeo longo (fora da seção Shorts, sem `#shorts`), com `views` ou mais e dentro de `dias`. Descarte já aqui, anotando o motivo: "Full Movie", "Drama", "Episode", "Short Film" ou corte de filme no título; título ou descrição numa língua fora de `criterios.idiomas` (com `todos`, qualquer língua passa); marca ou mídia grande conhecida.
4. **Para cada candidato**, pegue os dois links na própria página da busca: `find` com o começo do título (dá `href="/watch?v=..."`) e `find` com o nome do canal (dá `href="/@nome"`). Grave **`<pasta>/candidatos/<handle sem @>.json`**:
   `{ "tema", "handle", "nome", "link": "https://www.youtube.com/@<handle>", "titulo", "linkVideo", "views", "idade", "duracao", "busca", "origem": "amplo" }`.
   Um arquivo por canal: se o mesmo canal aparecer de novo, mantenha o vídeo com mais views.
5. Atualize `agentes/<id>.json` a cada página (`passo`, `tema`, `paginas`). No teto do tema (`paginasPorTema`), passe ao próximo.

No fim, grave **`<pasta>/buscas/<id>.json`**: `[{ "tema", "busca", "filtro", "url", "candidatos": N, "descartadosNaBusca": [{ "titulo", "canal", "motivo" }] }]`, marque `agentes/<id>.json` como `terminou` (ou `parou`, com `parada`) e responda em poucas linhas: quantos candidatos por tema e qualquer parada.
