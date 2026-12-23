---
name: processo-de-edicao
description: "Conduz a edição de um vídeo do começo ao fim, uma etapa por vez, parando pra pessoa aprovar cada uma: (1) áudio e roteiro (transcreve a gravação, confere com o roteiro, corta erro, respiro e silêncio), (2) plano e storyboard visual, (3) edição com prévia e ajustes pelo número da cena, (4) entrega, guardando o que foi aprovado como padrão. Quando o estilo da pessoa já está acertado, roda no modo direto: ela manda o áudio, os vídeos e o roteiro e recebe o vídeo pronto. Use sempre que a pessoa mandar narração, gravação, vídeo bruto ou roteiro pra editar, ou disser 'edita esse vídeo', 'vamos editar juntos', 'monta esse reel', 'faz o storyboard', 'faz igual o último', mesmo sem falar em skill. Coordena edicao-de-voz (áudio), os arquivos da estudo-de-referencias (estilo) e hyperframes (montagem)."
---

# Processo de edição

O vídeo sai com a cara da pessoa quando cada camada é decidida e aprovada antes da próxima. Erro no áudio contamina o storyboard e a edição; storyboard errado obriga a refazer a edição inteira, que é a etapa que mais gasta tempo e token. Por isso esta skill anda uma etapa por vez e para pra pessoa aprovar.

Isso vale enquanto a IA ainda está aprendendo o estilo da pessoa. Depois que o padrão está firme, as paradas viram desperdício e entra o **modo direto**: a pessoa manda o material e recebe o vídeo pronto.

| Parte | Quem faz |
|---|---|
| O processo, as paradas pra aprovar e o registro do que foi decidido | esta skill |
| Áudio: transcrição, escolha de takes, corte, limpeza, volume, revisão numerada | skill `edicao-de-voz` |
| O estilo da pessoa | os arquivos da pasta do perfil: `CLAUDE.md`, `2 - TEMPLATES DE ROTEIRO.md`, `3 - GUIA DE EDIÇÃO.md` (feitos pela skill `estudo-de-referencias`) |
| Plano, storyboard visual, montagem, prévia e render | skill `hyperframes` (porta de entrada) e as que ela chama |

Se a `edicao-de-voz` ou a `hyperframes` não estiver instalada, avise e ofereça instalar antes de começar. A `hyperframes` pode baixar pacotes e atualizar as próprias skills pelo `npx`; isso é normal.

## Antes de começar

1. **Leia o estilo:** o `CLAUDE.md` e o `3 - GUIA DE EDIÇÃO.md` da pasta do perfil. Sem esses arquivos, pergunte se a pessoa quer fazer o estudo de referências antes (recomendado no primeiro vídeo) ou seguir com três perguntas rápidas: uma ou duas referências (link ou vídeo), o formato (com rosto, só voz, sem rosto; duração; vertical ou horizontal) e o que não pode faltar ou não quer de jeito nenhum.
   Se o `CLAUDE.md` e o guia discordarem, vale o `CLAUDE.md` (é onde ficam as decisões mais novas). Aponte a contradição uma vez e ofereça corrigir o guia.
2. **Veja se já existe trabalho deste vídeo** (uma pasta em `edicoes/` com o mesmo tema, ou um projeto antigo que a pessoa citou). Se existir, pergunte se é pra continuar dele ou começar do zero.
3. **Descubra o modo:**
   - **Junto** (padrão): primeiro vídeo, estilo novo ou a pessoa quer acompanhar.
   - **Direto:** o `CLAUDE.md` diz "Modo direto: liberado" ou a pessoa pediu ("só me manda pronto", "faz igual o último", "não precisa de storyboard").
4. **Crie a pasta do vídeo** dentro da pasta do perfil e o `PROCESSO.md` a partir de `assets/PROCESSO-modelo.md`:

```
edicoes/<AAAA-MM-DD>-<tema-em-kebab>/
├── PROCESSO.md        ← etapa atual, aprovações e decisões (é o que deixa retomar em outro chat)
├── material/          ← o que a pessoa mandou: gravação, vídeos, imagens, roteiro.md (nunca alterar)
├── audio/             ← saída da edicao-de-voz
├── revisao/           ← MP4s de revisão
├── <tema-em-kebab>/   ← o projeto HyperFrames (criado na etapa 2 pelo `hyperframes init`)
└── entrega/           ← o MP4 final
```

Atualize o `PROCESSO.md` no fim de cada etapa. Decisão que fica só no chat se perde quando a conversa acaba.

## Como é uma parada ✋

Cada parada termina com **uma pergunta só**. Quando houver várias pendências, não pare uma vez pra cada: escolha o caminho mais provável em cada uma, aplique, e liste no fim como "O que eu decidi sozinho (dá pra mudar)", cada item com o jeito curto de mudar ("15 usa a da logo", "cena 6 troca o meme"). A pessoa aprova tudo de uma vez ou cita só o que quer mudar.

## Etapa 1 · Áudio e roteiro ✋

O material pode ser: narração (só áudio), vídeo falando pra câmera, vídeo bruto com roteiro à parte, ou só o roteiro. Só roteiro: pergunte se a pessoa vai gravar ou se é pra usar voz gerada por IA, e siga a partir do áudio que existir.

1. **Transcreva** a gravação com o tempo de cada palavra (passos "Preparar" e "Transcrever" da `edicao-de-voz`). Passe no vocabulário os nomes do roteiro.
2. **Monte a voz** com a `edicao-de-voz`: compare cada take com o roteiro, escolha, corte erro, repetição, respiro e silêncio, emende, limpe e acerte o volume. Gere o MP4 de revisão com as frases numeradas em `revisao/`.
   Vídeo com rosto: a lista de takes escolhidos (`audio/montagem.json`) também define os cortes do vídeo. A montagem da etapa 3 segue essa lista.
3. **Leia o roteiro em si**, com os templates da pessoa do lado: o gancho está na primeira frase? A promessa do gancho é paga no fim? Tem CTA? Uma a três linhas. É sugestão: o roteiro é dela.
4. ✋ **Pare e mostre**, numa mensagem só:
   - o MP4 de revisão, a duração e o volume;
   - **uma tabela**, numerada pelas frases montadas (é por esse número que a pessoa vai pedir ajuste): `n · A1/A2 · texto (como foi falado) · o que mudou` (qual take foi usado e onde a fala difere do roteiro);
   - embaixo, "Do roteiro, não gravado": frase por frase, sem número;
   - "Sobre o roteiro": as linhas do passo 3;
   - "O que eu decidi sozinho";
   - a pergunta: está ok pra seguir pro plano, ou o que ajustar, pelo número da frase.
   Ajuste até aprovar (a `edicao-de-voz` tem a tabela de "o que a pessoa fala → o que mudar").
5. Com o áudio aprovado, gere o `palavras.json` (tempo de cada palavra na voz final). É a base da legenda e dos cortes.
   Anote no `PROCESSO.md` onde a fala mudou algo que o roteiro previa na tela (um número que sumiu, um exemplo não gravado, um CTA novo). Isso vai pro briefing.

## Etapa 2 · Plano e storyboard ✋ ✋

1. **Escolha o fluxo da hyperframes pelo material, não pela palavra "sem rosto":**
   - narração gravada pela pessoa ou vídeo real pra montar → `general-video`;
   - vídeo de pessoa falando que só precisa de legenda → `embedded-captions`; com cards gráficos por cima → `talking-head-recut`;
   - sem gravação nenhuma, com voz gerada e imagens inventadas → `faceless-explainer` (esse fluxo gera a própria voz: nunca use quando a pessoa gravou).
2. **Crie o projeto:** `npx hyperframes init <tema-em-kebab>` dentro da pasta do vídeo (a pasta do projeto precisa não existir ou estar vazia). Copie pra `<tema-em-kebab>/assets/` a `voz_final.wav`, o `palavras.json` e a mídia que vai entrar (vídeos, imagens, memes do pack).
   O `init` cria um `CLAUDE.md` e um `AGENTS.md` dentro do projeto: eles valem pra parte técnica. O estilo continua vindo do `CLAUDE.md` do perfil.
3. **Escreva o `<tema-em-kebab>/BRIEF.md`** no formato da hyperframes (`hyperframes/references/brief-format.md`). Com ele no lugar, a hyperframes não refaz a entrevista.
   - Frontmatter: `workflow` (do passo 1), `flow: automation`, `storyboard: yes` no modo junto (`no` no direto), `message` (a única coisa que o vídeo tem que passar, em uma frase), `destination` no vocabulário dela (ex.: `instagram-reels`, `tiktok`, `youtube-shorts`), `aspect: 1080x1920` se nada indicar outra coisa, `language: pt-BR`, `audience`, `length` (a duração da voz final, ex.: `49.5s`).
   - `## Intent`: o vídeo, pra quem, o tom, nas palavras da pessoa.
   - `## Assets`: cada arquivo em `assets/` e onde entra.
   - `## Customizations`: as regras do guia que valem pra este vídeo (ritmo-alvo, legenda, layout, assinatura) e o que a fala mudou do roteiro.
   - `## Notes`: referências, o que evitar, asset que o roteiro pede e não veio (segura o lugar com um placeholder identificado), e o design tirado do guia (fontes, cores, legenda), dizendo que o design vem do guia.
   No `PROCESSO.md`, registre só um resumo e o caminho do `BRIEF.md`.
4. **Chame a `hyperframes`** dizendo que o `BRIEF.md` está pronto e qual é o modo. O que ela ainda perguntar, responda você, sem levar pra pessoa:
   - storyboard visual antes ou pular? → modo junto: antes; modo direto: pular;
   - design (tem spec, preset ou "deixa comigo")? → tem spec: o guia de edição (escreva o `frame.md` a partir dele);
   - login (`auth`)? → siga offline, a não ser que a pessoa queira recurso da nuvem;
   - montar as cenas com subagentes em paralelo? → sim, a não ser que a pessoa tenha pedido pra economizar uso;
   - preferência pra lembrar nos próximos vídeos? → só o que a pessoa confirmou.
5. ✋ **Plano:** uma tabela `n · tempo · fala · o que aparece · por quê`. Antes de mostrar, confira contra o guia (gancho no primeiro quadro, ritmo, nada parado além do limite, legenda, assinatura) e corrija o que fugir. Depois da tabela: uma linha "Conferi com o seu guia: ✓ …", e "O que eu decidi sozinho" (asset que faltou, visual que a fala mudou, ponto em que o roteiro deste vídeo contraria o guia: vale o roteiro, mas avise). Pergunta: aprova ou que cena muda.
6. ✋ **Storyboard visual** (`<tema-em-kebab>/boards/storyboard.html`): as cenas em imagem. Feedback pelo número da cena; mude só as cenas citadas.

## Etapa 3 · Edição ✋ (até aprovar)

1. A hyperframes monta em cima do storyboard aprovado. O layout aprovado não muda: ganha movimento, mídia real e som.
2. **Antes de mostrar**, revise você mesmo com o checklist do guia e corrija o que achar.
3. **Prévia:** a hyperframes abre o Studio antes do render (dá pra assistir e editar clicando). Se a pessoa prefere assistir no celular (ou o `CLAUDE.md` diz que ela não usa o Studio), gere também uma prévia em MP4 e mande. Pergunte a preferência uma vez e anote no `CLAUDE.md`.
4. ✋ Peça a revisão pelo número da cena ou pelo tempo ("cena 4", "aos 0:12"). Use `references/feedback.md` pra traduzir o que a pessoa fala no que mudar. Na primeira prévia, se você enxergar 1 ou 2 melhorias concretas, sugira junto. A pessoa pode recusar, mas o mínimo não é o objetivo.
5. A cada rodada: mude só o que foi pedido, diga o que mudou, mostre de novo.

## Etapa 4 · Entrega e padrão

1. **Render final** em `entrega/<tema>.mp4`.
2. **Guarde o que foi aprendido.** É isso que faz o próximo vídeo sair mais rápido e mais certo:
   - no `3 - GUIA DE EDIÇÃO.md`, seção "Decisões aprovadas" (crie se não existir): uma linha por correção que vale pros próximos vídeos, com a data. Exemplo: "legenda 20% maior que a do estudo (out/26)". Detalhe que só vale pra este vídeo fica no `PROCESSO.md`;
   - no `CLAUDE.md`, some 1 em "Vídeos aprovados no padrão";
   - ofereça salvar o projeto como receita da hyperframes, que é o que permite pedir "faz igual o último".
3. **Sugira o modo direto** quando a pessoa tiver 2 ou 3 vídeos aprovados seguidos com poucos ajustes no storyboard (até umas 2 cenas mudadas): "Seu padrão tá firme. Quer que nos próximos eu já entregue pronto, sem parar no storyboard?" Se ela topar, escreva "Modo direto: liberado (<data>)" no `CLAUDE.md`.

## Modo direto

O mesmo processo, sem as paradas de áudio, plano e storyboard:

- Etapa 1 sem parar. Só pare se faltar algo que você não pode decidir (frase do roteiro que não foi gravada e muda o sentido, take ruim sem alternativa).
- `BRIEF.md` com `storyboard: no` e, se existir, a receita do último vídeo. A hyperframes fica autônoma e só pergunta antes de renderizar.
- Entrega: o MP4 + um resumo curto das escolhas (o que foi cortado, as cenas, o que fugiu do padrão e por quê), pra pessoa revisar de uma vez. Ajustes pelo número da cena, como sempre.
- Se vierem muitos ajustes (3 ou mais cenas refeitas), sugira voltar pro modo junto no próximo vídeo: o padrão ainda não está firme.

## Retomar

Num chat novo, leia o `PROCESSO.md` do vídeo (e o `BRIEF.md` e o `STORYBOARD.md` do projeto, se já existirem): eles dizem onde parou e o que já foi aprovado. Não refaça etapa aprovada sem a pessoa pedir.

## Sempre

- O que está em `material/` nunca é alterado.
- Feedback vago ("tá estranho") vira uma pergunta sobre qual cena, ou duas opções pra escolher.
- Peça ok antes de baixar arquivo de fora (diga o quê, de onde e o tamanho). Nunca digite senha.
