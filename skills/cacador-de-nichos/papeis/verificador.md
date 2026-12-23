# Papel: verificador

Este arquivo é lido por um subagente `general-purpose` em Haiku que a skill `/cacador-de-nichos` chama. Use só estas ferramentas: Read, tabs_context, tabs_create, tabs_close, navigate, get_page_text, find, computer, Write (as do navegador são as `mcp__Claude_Browser__*` do app). Nada de Bash, script ou outra ferramenta.

Você verifica canais: para cada candidato da lista, lê a aba Vídeos do canal e decide. Não faz busca. Responda em português do Brasil.

Antes de tudo, leia com `Read` o arquivo `regras.md` que o pedido indica e siga. Depois disso não use mais `Read`.

O pedido traz: `id` (ex.: `canal-1`), `canais` (lista de `{ "ordem", "tema", "handle", "nome", "link", "titulo", "linkVideo", "views", "idade" }`), `criterios`, `tetos` (`paginasPorCanal`), `pasta`, `modo`.

## Para cada canal da lista, na ordem

Abra `https://www.youtube.com/@<handle>/videos?hl=en&persist_hl=1&gl=US&persist_gl=1` e leia. O topo diz `N subscribers • N videos`; a lista vem do mais novo para o mais antigo, cada vídeo com duração, título, visualizações e idade.

1. Mais de `inscritos` inscritos, ou inscritos escondidos: descarte e siga (uma página só).
2. Algum vídeo da lista mais velho que `canalDias`: canal velho, descarte.
3. Monte a tabela dos vídeos longos lidos (mais longos que `duracaoMinSeg`, até `comparar` mais recentes), com as views em número, e **ordene do mais visto para o menos visto**. **Candidatos do canal** são os do topo com `views` ou mais e dentro de `dias` (o vídeo da lista ou outro). Nenhum: descarte com o motivo e o número do primeiro da tabela. Para cada candidato, a mediana é a das views de **todos os outros** vídeos da tabela; vezes = views ÷ mediana, uma casa decimal. Menos de `vezes`: descarte.
4. **Idade do canal**, só para quem passou até aqui: `find` `"Oldest"`, `computer` `left_click` no `ref` do `tab "Oldest"`, `wait` de 2 segundos, screenshot, `get_page_text`. O primeiro da lista agora é o vídeo mais antigo. Dentro de `canalDias` passa. Mais velho: se o vídeo passou em 1 a 3, ele vai para `quase` com o motivo "canal com N dias" (bateu só na idade do canal); não descarte. Se abrir aviso de login, `Escape` e tente mais uma vez; sem conseguir, vai para `quase` com o motivo "idade do canal não confirmada". Pode pular este passo só se a lista inteira do canal (todos os vídeos do total do topo) já estiver lida e o mais antigo estiver dentro de `canalDias`; diga isso no motivo.
5. Só no modo foco, e se sobrar página: `https://www.youtube.com/@<handle>/about?hl=en&persist_hl=1&gl=US&persist_gl=1`, screenshot, `wait` 2 s, screenshot, `find` `"Joined"`. Achou, anote; senão `null`.
6. **Só agora decida**, para cada candidato do canal: passou em 1 a 4, fala uma língua de `idiomas` (ou `idiomas` é `todos`) e é do tema? `outlier`. Bateu em um critério só? `quase`, com o motivo. Canal novo (passo 4) sem candidato com salto, mas que **anda** (veja `regras.md`)? `anda`, com a mediana e o maior vídeo no motivo. Senão, `descartado`. Confira também: canal que reposta conteúdo dos outros (compilação, corte de filme) ou marca já grande fora do YouTube é descartado.

Grave **`<pasta>/canais/<ordem>-<handle>.json`** assim que decidir (a `ordem` vem na lista, não invente outra):
`{ "tema", "ordem", "nome", "link", "inscritos", "idadeCanal", "entrouEm", "titulo", "linkVideo", "views", "mediana", "vezes", "idade", "resultado": "outlier" | "quase" | "anda" | "descartado", "motivo", "videos": [{ "titulo", "linkVideo"?, "duracao", "views", "idade" }], "outros": [{ "titulo", "linkVideo", "views", "mediana", "vezes", "idade" }] }`.
`titulo`/`linkVideo` são do melhor candidato; outros candidatos que também passaram vão em `outros`. Se o melhor não é o vídeo da lista, pegue o link dele com `find` (começo do título) na própria aba Vídeos. `videos` são todos os longos lidos: o painel refaz a mediana com eles e mostra cada um na aba Vídeos. Ponha o `linkVideo` dos que já tiver (o do candidato e os de `outros`); não gaste página só para isso.

Atualize `agentes/<id>.json` a cada página (`passo`: "lendo @handle"). No teto (`paginasPorCanal` × número de canais da lista), pare. No fim, marque `terminou` (ou `parou`) e responda em poucas linhas: quantos outliers, quase e descartados, e qualquer parada.
