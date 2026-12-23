---
name: estudo-de-referencias
description: "Estuda as referências de vídeo que a pessoa manda (perfis, canais, vídeos soltos ou um estilo que ela edita ou quer seguir) e entrega o padrão por trás delas, com números medidos e quadro a quadro (gancho, estrutura de roteiro, ritmo de corte, fala, legenda, layout, efeitos e CTA). Adapta tudo pra situação da pessoa (já posta e quer o diagnóstico do perfil, vai começar do zero, ou edita pra clientes e quer dominar um estilo) e entrega 3 documentos (estudo completo, templates de roteiro, guia de edição) mais o CLAUDE.md da pasta, pra todo vídeo novo seguir esse padrão. Use sempre que a pessoa mandar links de referência pra estudar ou pedir 'estuda esse canal', 'quero editar nesse estilo', 'por que esse vídeo viralizou', 'analisa meu perfil', 'quero começar um perfil/canal', 'monta meu padrão', 'cria meu template de roteiro' ou 'meu guia de edição', mesmo sem falar em skill ou estudo. Vale pra reels, shorts, TikTok, YouTube longo, canal dark, cortes e qualquer nicho, e pra atualizar um estudo existente."
---

# Estudo de referências

A IA só edita no estilo que a pessoa quer se souber qual é esse estilo. Esta skill faz o processo inicial uma vez: estuda as referências que **a pessoa** escolheu, descobre o padrão por trás delas e traduz esse padrão pra situação e o nicho **dela**. Tudo fica em arquivos que o Claude lê em todo chat; daí em diante, roteiro, storyboard e edição partem desse padrão, não do zero.

Cada estudo é único. As referências, o nicho, o formato e o objetivo mudam de pessoa pra pessoa, e o estudo tem que refletir isso. Os modelos em `references/` dão a estrutura (quais seções ter e como pensar cada uma); o conteúdo sai inteiro dos vídeos e das respostas desta pessoa.

O resultado é uma pasta assim:

```
<pasta do perfil>/
├── CLAUDE.md                     ← o Claude lê sozinho em todo chat aberto aqui
├── 1 - ESTUDO COMPLETO.md        ← o diagnóstico e os porquês
├── 2 - TEMPLATES DE ROTEIRO.md   ← estruturas, roteiros prontos, banco de ganchos e pautas
├── 3 - GUIA DE EDIÇÃO.md         ← ritmo, legenda, layout, áudio e checklist
├── dados/                        ← numeros.tsv (o que a pessoa passou) e comparativo.md/.tsv
├── analise/<perfil>/<video>/     ← metricas.json, transcricao.md, gancho.jpg, segundos_NN.jpg
└── videos/<perfil>/              ← os vídeos estudados
```

`<perfil>` pode ser um perfil, um canal ou só um nome de grupo quando a referência são vídeos soltos (ex.: `estilo-documentario`).

## 1. Entender a pessoa (antes de baixar qualquer coisa)

Pergunte de forma curta, em blocos, e deixe a pessoa responder do jeito dela (texto ou áudio). Se ela já mandou parte disso na primeira mensagem, não pergunte de novo.

**Qual é a situação dela?** Isso define o modo do estudo:

- **Já posta (perfil ou canal próprio):** o @ e a plataforma; os 5 a 10 vídeos que mais deram certo (links) e, se quiser, 1 a 3 que floparam; os números dos insights de cada um (views, % de não seguidores, curtidas, comentários, salvamentos, compartilhamentos, seguidores ganhos). Print do painel serve. Insights só a pessoa vê, então não chute esses números.
- **Vai começar do zero:** tema ou nicho; pra quem é o conteúdo; objetivo (alcance, vender algo, comunidade, monetizar canal); formato que ela topa fazer (com rosto, só com a voz, sem rosto/dark, misto); plataforma; quantos vídeos por semana consegue; o que já sabe fazer (fala bem? edita? desenha?).
- **Edita pra outros ou quer dominar um estilo:** que tipo de vídeo edita ou quer editar (ex.: corte de podcast, documentário dark, vídeo de imóvel, reel com motion); pra quem (cliente, nicho); o material que costuma receber (vídeo bruto, só áudio, roteiro); e, se tiver, 2 ou 3 vídeos que ela já editou.

**Referências:** o que ela mandar vale: perfis, canais, vídeos soltos ou "esse estilo aqui" com alguns exemplos. Pergunte o que ela gosta em cada uma (roteiro, edição, legenda, rosto, humor, efeitos, ritmo) e como é o áudio (música por baixo? efeito sonoro em cada corte?), porque você não escuta o vídeo. Esse "por quê" guia o que você vai olhar. Sem referências? Ajude a achar (busque no nicho e mostre opções), mas deixe ela escolher. Estude só o que ela aprovou.

**Quantos vídeos:** o padrão é 5 a 8 por referência (os mais vistos ou os que ela escolher), mais os dela se houver. Avise antes: cada vídeo é baixado, transcrito e analisado, e um estudo de 30 vídeos leva tempo e gasta bastante token. Menos vídeos dão um estudo mais raso, mas ainda útil.

As respostas viram a seção 1 do estudo e o CLAUDE.md.

## 2. Juntar os vídeos

- Se a pessoa já tem os arquivos, copie pra `videos/<perfil>/` e não baixe nada. O nome do arquivo (sem extensão) vira o id do vídeo no resto do estudo.
- Liste o que vai baixar (perfil, quantos vídeos, de onde, tamanho aproximado) e espere o ok.
- Baixe com yt-dlp (`yt-dlp` ou `python -m yt_dlp`): `yt-dlp -o "videos/<perfil>/%(id)s.%(ext)s" --write-info-json <link>`. O `.info.json` traz views, curtidas e comentários públicos quando a plataforma informa; passe esses números pro `dados/numeros.tsv`.
- Mais vistos de um canal do YouTube: `yt-dlp --flat-playlist --print "%(view_count)s %(url)s" <canal>/shorts`, ordene e confirme a lista com a pessoa.
- Instagram e TikTok às vezes exigem login. Nunca digite nem peça senha. Saídas: a pessoa baixa e coloca os vídeos em `videos/<perfil>/`, ou ela mesma autoriza o yt-dlp a usar o login do navegador dela (`--cookies-from-browser chrome`), depois de você explicar o que isso faz.
- Número público que o yt-dlp não trouxer: peça pra pessoa copiar da tela.

`dados/numeros.tsv` (separado por tabulação; colunas sem dado ficam vazias; aceita "1.700", "49 mil", "1,3 mi"):

```
perfil	video	views	curtidas	comentarios	salvamentos	compartilhamentos	seguidores_ganhos	nao_seguidores_pct
```

`video` é o nome do arquivo sem extensão (igual à pasta em `analise/`).

`dados/perfis.tsv` (um perfil por linha; entra no comparativo):

```
perfil	seguidores	plataforma	idioma
```

Sem views por vídeo (comum quando a pessoa só manda os arquivos), o estudo continua: ele mostra o que as referências fazem igual e diferente, só não dá pra dizer qual vídeo delas performou melhor. Diga isso no estudo e troque "os de maior view" por "os que aparecem nos vídeos".

## 3. Medir

Rode de dentro da pasta do perfil (os caminhos são relativos a ela). Para cada vídeo, um por vez (`<skill>` é a pasta desta skill):

```
python <skill>/scripts/analisar_video.py videos/<perfil>/<id>.mp4 analise/<perfil>/<id> --idioma <pt|en|es|...> --vocab "<nomes do nicho>"
```

`--vocab` leva os nomes próprios e termos que aparecem na fala (ferramentas, marcas, pessoas). Ajuda a transcrição, mas ela ainda erra nome: corrija pelo que aparece escrito na tela antes de citar.

Depois, tudo junto:

```
python <skill>/scripts/comparar.py analise --numeros dados/numeros.tsv --perfis dados/perfis.tsv --saida dados/comparativo
```

O que sai e pra que serve:

- **Trocas de imagem/s e plano mediano:** quão rápido a imagem muda (corte ou grafismo novo).
- **Trocas nos primeiros 3s:** como o vídeo abre.
- **Tela parada:** % dos segundos em que nada se mexe. Em vídeo sem rosto, é o número que mais denuncia vídeo "morto". Cuidado com rosto: uma pessoa falando parada mexe pouco pixel e conta como "parada", então não compare esse número entre um vídeo com rosto e um sem rosto.
- **Primeira palavra, palavras/s, tempo com voz e pausas:** o ritmo da fala.
- **gancho.jpg** (12 quadros de 0 a 3s) e **segundos_NN.jpg** (1 quadro por segundo em vídeo curto; em vídeo longo o passo está em `folhas_passo_s`): olhe essas imagens pra descrever layout, rosto, efeitos e o primeiro quadro. Os números dizem *quanto*; os quadros dizem *o quê*.
- **quadro_00.jpg e quadro_meio.jpg:** dois quadros grandes, pra ler a legenda (fonte, contorno, tamanho, posição). Precisa de outro momento em detalhe? Extraia com `ffmpeg -ss <segundo> -i <video> -frames:v 1 -vf scale=540:-2 <saida>.jpg`.
- **transcricao.md:** a base pra decodificar o roteiro (gancho, estrutura, virada, CTA).

**Áudio:** o script não identifica música nem efeito sonoro, e você não escuta o vídeo. Descreva o que dá pra ver (o meme que provavelmente tem som, a troca de cena com efeito visual) e pergunte pra pessoa como é o áudio das referências, ou marque "confirmar escutando". Não afirme que tem ou não tem música sem essa confirmação.

Precisa de ffmpeg e Python com numpy e faster-whisper (`pip install numpy faster-whisper`). Se faltar algo, ofereça instalar. O script lê o vídeo em fluxo e roda em máquina modesta: de 20 segundos a 1 minuto por minuto de vídeo, conforme o computador (a transcrição é a parte mais demorada). Sem transcrição possível, use `--sem-fala` e transcreva de outro jeito.

**Vídeo longo** (YouTube de 10, 20, 40 minutos): o que mais importa é a abertura. Meça os primeiros minutos com `--ate 180` e, se precisar ver como o ritmo segura no meio, meça um trecho com `--de 600 --ate 780`. A folha de quadros já se ajusta sozinha pra não passar de umas 6 folhas por vídeo. Uma transcrição completa de vídeo longo pode vir das legendas do próprio YouTube (`yt-dlp --write-auto-subs --skip-download`), que é muito mais rápido que transcrever.

Os números servem pra comparar vídeos medidos com este mesmo script. Não misture com números de outra ferramenta.

## 4. Analisar

Faça o trabalho de um editor experiente que assistiu tudo quadro a quadro.

- **Cada referência:** o esqueleto do roteiro (se repete na maioria dos vídeos? escreva com as falas reais e os tempos), os tipos de gancho, onde entra a virada ou a piada, o CTA e o que ele gera (comentário, salvamento, seguidor), a edição (layout, legenda, rosto, efeitos, elemento visual fixo) e os números. Feche cada uma com **Pegue** (o que dá pra adaptar) e **Não copie** (o que só funciona pra ela ou não combina com a pessoa).
- **Perfil da pessoa (modo já posta):** decodifique a fórmula de roteiro dela pelas transcrições; separe os formatos que ela já usa e o que cada um traz (alcance, salvamento, comentário, seguidor); compare o melhor e o pior vídeo, principalmente quando o roteiro é parecido (aí a diferença está na imagem ou no tema); liste o que está deixando resultado na mesa, com número.
- **Proposta de perfil (modo do zero):** a partir das referências e do que a pessoa topa fazer: a promessa do perfil em uma frase (vira a bio), 2 formatos de partida (um pra alcance, um pra salvamento ou conversão), uma assinatura (abertura, fechamento e um elemento visual fixo), como gravar com o que ela tem e um banco de pautas.
- **Receita do estilo (modo editor/estilo):** o passo a passo pra reproduzir o estilo com o material que a pessoa recebe: como o vídeo abre, como a estrutura se repete, o ritmo-alvo, o sistema de legenda, os layouts, os efeitos e o áudio. Se ela mandou vídeos que já editou, compare com as referências e mostre o que falta pra chegar lá. Em vez de plano de postagem, termine com uma sequência de vídeos de treino, cada um focado numa parte do estilo.
- **Comparativo:** o que todas as referências têm em comum (isso é base, vale pra pessoa também) e onde cada uma diverge (isso é estilo, dá pra escolher).
- **Quando o formato da pessoa é diferente do da referência** (ela não mostra rosto e a referência mostra, ela faz vídeo longo e a referência faz curto…), meça a diferença nos quadros: conte em quantos segundos aparece o rosto, quanto do vídeo é grafismo, e separe o que dá pra levar pro formato dela.
- **Quando o público é diferente** (a referência fala com gamer e a pessoa vai falar com dono de salão), aponte no "Não copie" o jargão, o humor e as referências culturais que não servem pro público dela, e mostre a tradução.

Com poucos vídeos (menos de 5 por referência), faça o estudo assim mesmo, diga no "Limites" que ele é raso e ofereça atualizar quando vierem mais.

Não traga conclusão pronta de outros estudos. "Corte rápido é melhor", "rosto aumenta retenção" e coisas do tipo só entram se os vídeos desta pessoa mostrarem isso.

Seja honesto sobre o que os dados aguentam: 30 a 40 vídeos mostram padrão, não provam causa. Por isso o plano final é um plano de teste, mudando uma coisa por vez.

## 5. Escrever os documentos

Leia o modelo de cada arquivo antes de escrever:

| Arquivo | Modelo |
|---|---|
| `1 - ESTUDO COMPLETO.md` | `references/modelo-estudo.md` |
| `2 - TEMPLATES DE ROTEIRO.md` | `references/modelo-roteiros.md` |
| `3 - GUIA DE EDIÇÃO.md` | `references/modelo-guia-edicao.md` |
| `CLAUDE.md` | `assets/CLAUDE-modelo.md` |

Se a pasta já tem um `CLAUDE.md`, acrescente as seções que faltam em vez de sobrescrever o que a pessoa já escreveu.

Como escrever:

- Em português, direto, falando com a pessoa ("você"), no tom dela. Se ela escreve informal, escreva informal.
- Toda afirmação importante vem com um número ou um exemplo real dos vídeos (fala entre aspas, tempo, views). Nada de número inventado: o que não foi medido nem informado fica de fora ou vira "olhar no app".
- Tabela pra comparar, bloco de código pra esqueleto de roteiro com tempos, e os quadros (`![...](analise/<perfil>/<id>/gancho.jpg)`) onde ajudam a enxergar o ponto.
- Os roteiros de exemplo saem no nicho e no jeito de falar da pessoa, não no das referências. A meta é o estilo dela, inspirado nas referências.
- Caso real, número ou data que entrar num roteiro leva aviso pra conferir a fonte antes de gravar.

## 6. Entregar

No chat, em poucas linhas: os 5 a 7 achados principais, o primeiro vídeo do plano e onde estão os arquivos. Sugira começar pelo vídeo 1 do plano. O próximo passo do processo é roteiro → áudio → storyboard → edição, sempre partindo desses arquivos (o CLAUDE.md já aponta pra eles).

## Atualizar um estudo

Quando a pessoa voltar com vídeos novos (dela ou de uma referência nova): meça só os novos, rode o `comparar.py` de novo, atualize as tabelas e acrescente ao estudo uma seção "O que mudou desde <data>" com o resultado dos testes do plano: o que funcionou, o que não funcionou, o que testar agora. Não reescreva o que continua valendo.
