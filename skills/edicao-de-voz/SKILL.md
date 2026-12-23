---
name: edicao-de-voz
description: "Edição de diálogo da narração: pega a gravação bruta da voz (vídeo ou áudio), transcreve com o tempo de cada palavra, escolhe o melhor take de cada frase, corta erro, repetição, respiro e silêncio, monta em J-cut (a próxima frase entra antes da anterior acabar), limpa zumbido e chiado, trata a voz e acerta o volume, e gera o MP4 de revisão com as frases numeradas pra pessoa escutar e aprovar antes de qualquer storyboard ou edição. Use sempre que a pessoa mandar uma gravação de voz, narração ou vídeo falado pra limpar, cortar os erros, tirar respiro, montar a narração, acertar o volume ou transcrever certinho, ou pedir 'deixa eu escutar', mesmo sem falar em skill, J-cut ou LUFS. Também serve pra ajustar o áudio pelo feedback ('o 12 tá repetindo', 'o 19 tem respiro') e pro mix final da voz com música e efeitos. É a etapa 1 da skill processo-de-edicao."
---

# Edição de voz

O nome técnico disso é **edição de diálogo** (*dialogue editing*) + **tratamento de voz**: seleção de takes, corte de silêncio e respiro, **J-cut** (*split edit*: o áudio da próxima frase entra antes da anterior acabar), redução de ruído, EQ, de-esser, compressão e normalização de **loudness** (LUFS). O vídeo numerado que a pessoa escuta é uma **cópia de revisão** (*review copy*).

## Por que desse jeito

- **Áudio primeiro, aprovado pela pessoa.** Legenda palavra por palavra, tempo dos cortes, imagens e memes se apoiam na voz final. Mudar a voz depois custa refazer todo o resto. Por isso: áudio → aprovação → storyboard → edição.
- **Ritmo de vídeo curto.** A frase seguinte entra em cima da última palavra da anterior. Pausa morta derruba retenção.
- **Voz alta e presente:** -11 LUFS integrado por padrão (com compressão e presença). Se a pessoa achar alto, use -14 (`--alvo -14`). Efeito sonoro e música sempre abaixo da voz.

## Fluxo

Os scripts ficam em `scripts/` desta skill. Tudo vai pra `<projeto>/audio/` e a revisão pra `<projeto>/revisao/`. A gravação original nunca é alterada. (Chamada pela `processo-de-edicao`, `<projeto>` é a pasta do vídeo em `edicoes/`.)

1. **Preparar:** `preparar_audio.py <gravação> <projeto>/audio` → `bruto48.wav` (montagem) e `bruto16.wav` (transcrição).
2. **Transcrever a gravação bruta:**
   - Muita repetição de take (o normal de quem grava várias vezes a mesma frase) → `transcrever_trechos.py bruto16.wav transcricao_bruta.json --auto --vocab "..."`. Cada trecho de fala é transcrito separado, e o tempo das palavras fica certo.
   - Gravação limpa → `transcrever.py bruto16.wav transcricao_bruta.json --vocab "..."`.
   - `--vocab` leva os nomes e jargões do roteiro (nome da pessoa, marcas, ferramentas, termos do nicho).
3. **Escolher os takes** comparando a transcrição com o roteiro (seção "Como escolher os takes").
   Use `envelope.py bruto48.wav ini-fim` pra achar o ponto exato quando precisar cortar no meio.
4. **Escrever `<projeto>/audio/takes.json`** (formato abaixo).
5. **Montar:** `montar_voz.py <projeto>/audio/takes.json` → `voz_montada.wav`, `voz_final.wav`, `montagem.json`.
   Ele imprime a tabela de clipes e o loudness. Confira se o zumbido detectado faz sentido (50/60/~90 Hz ou "nenhum").
6. **Revisão:** `revisao_audio.py <projeto>/audio` → `<projeto>/revisao/01-audio-revisao.mp4`.
   Mande o MP4 pra pessoa junto com a tabela "frase · trilha · texto" e peça o ok **por número de frase**.
   **Não siga pro storyboard nem pra edição sem o ok dela.**
7. **Ajustar pelo feedback** (tabela "O que a pessoa fala → o que mudar"), remontar, gerar nova revisão.
8. **Depois do ok:** `transcrever.py <projeto>/audio/voz_final.wav <projeto>/audio/transcricao_final.json --vocab "..."` e
   `alinhar_palavras.py <projeto>/audio` → `palavras.json` (texto corrigido do roteiro com o tempo de cada palavra
   na voz final; é a base da legenda e dos cortes).
9. **No mix final do vídeo** (música, efeitos, master): leia `references/mix-final.md`.

## takes.json

```json
{
  "fonte": "bruto48.wav",
  "takes": [
    {"ini": 5.40, "fim": 10.95, "texto": "Esse vídeo bateu mais de 100 mil visualizações…", "sobreposicao": 0.0},
    {"ini": 11.65, "fim": 12.30, "texto": "Se liga.", "sobreposicao": 0.16},
    {"ini": 52.98, "fim": 53.31, "texto": "numa", "corte_exato_fim": true, "sobreposicao": -0.03},
    {"ini": 54.70, "fim": 56.90, "texto": "pasta onde organizei todos os meus arquivos.", "corte_exato_ini": true, "sobreposicao": "colado"}
  ]
}
```

- `ini`/`fim`: o trecho do take na gravação, com uma folga. O script acha o começo e o fim da fala pela energia.
- `texto`: a frase **como foi falada**, com a grafia corrigida (nome próprio, número). É ela que vai pra legenda pelo `palavras.json`. Onde a fala difere do roteiro, anote na tabela de revisão, não no `texto`.
- `corte_exato_ini` / `corte_exato_fim`: usa o tempo como está, sem procurar a fala. Serve pra emenda no meio da frase
  e pra cortar respiro grudado na palavra.
- `sobreposicao` (segundos que a frase entra antes da anterior acabar):
  - **0,16** é um bom padrão;
  - **0,10–0,14** quando a anterior termina numa palavra curta, quando a frase precisa "respirar" ou antes do CTA;
  - **0,05** depois de pergunta ou pra frase de virada;
  - **negativo** (-0,03) pra palavra curta isolada não ser engolida;
  - **"colado"** pra emenda no meio da frase (sem sobrepor, crossfade de 8 ms).
  - Pergunta e resposta no mesmo take: separe em dois clipes pra poder dar 0,05 entre eles.
- Cortou um take no meio da fala? Use `corte_exato_fim`. Sem ele, a folga de 0,06 s depois do fim (`POS`) puxa o começo da palavra seguinte.
- Opcionais: `"config": {...}` sobrepõe a detecção (`ON_DB` -40, `OFF_DB` -49, `PAUSA_MIN` 0,16, `PAUSA_FICA` 0,07, …) e
  `"tratamento": {...}` sobrepõe a cadeia (`zumbido_hz`, `nr`, `presenca_ganho`, `deesser`, `limite`…; veja o topo de `montar_voz.py`).

## Como escolher os takes

- Leia a transcrição bruta inteira junto com o roteiro e marque, frase a frase, todas as tentativas.
- O melhor take quase sempre é **a última tentativa completa**, porque a pessoa regrava quando erra. Confirme pela energia
  (`envelope.py`): take que morre no fim ou atropela a palavra perde pra um anterior inteiro.
- **A não ser que o último perca uma fala do roteiro.** Às vezes a pessoa regrava e muda o texto (some uma pergunta, um exemplo,
  um número). Aí use o take que tem a fala, ou emende a parte que falta de um take anterior. Se não der, avise na revisão.
- **Você não escuta: a transcrição é o seu ouvido, e ela erra em take repetido.** O Whisper pode embolar ou trocar a ordem de
  takes parecidos. Quando a escolha depender do texto exato, retranscreva só os takes candidatos, um por um, com faixas na mão:
  `transcrever_trechos.py bruto16.wav candidatos.json 52.1-55.8 58.0-61.4 --vocab "..."`.
- Buraco longo sem nada transcrito (vários segundos): confira no `envelope.py` se é silêncio mesmo ou fala que a transcrição pulou.
- **Take que para no meio** ("mas aí, o…", "eu não…") nunca entra; use a tentativa seguinte.
- **Repetição dentro do take** (palavra dobrada, frase recomeçada) vira dois pedaços: o primeiro com `corte_exato_fim` no vale
  antes da repetição e o segundo com `corte_exato_ini` no começo da palavra boa, emendados com `"colado"`.
- **Respiro grudado no começo** da frase: `corte_exato_ini` no ponto logo depois do respiro (o vale no `envelope.py`).
- A frase pode juntar pedaços de takes diferentes, desde que a emenda caia num vale entre palavras.
- Corrija o `texto` pelo roteiro (a transcrição erra nome próprio e número).
- Frase do roteiro que não foi gravada: avise a pessoa. Não invente nem pule calado.

## O que a pessoa fala → o que mudar

| A pessoa fala | O que fazer |
|---|---|
| "recua mais os áudios", "mais dinâmica" | Aumentar as sobreposições (0,16 → 0,20) e/ou `PAUSA_FICA` menor (0,07 → 0,05). |
| "o take N tá repetindo" | A frase N tem trecho dobrado: escolha um take só ou corte a repetição com `corte_exato` + `"colado"`. |
| "tem ruído", "chiado", "zumbido" | Confira o `zumbido_hz` detectado (se veio "nenhum" e tem zumbido, ponha à mão: 60, 50 ou ~90). Suba `nr` (10 → 14). |
| "o N tem um respiro no começo" | `corte_exato_ini` da frase N no vale depois do respiro. |
| "tá baixo" / "tá alto" | `--alvo -10` / `--alvo -14`. |
| "tá abafado", "embolado" | `presenca_ganho` 2,5 → 3,5 e `embolado_ganho` -2,5 → -3,5. |
| "o s tá chiando" | `deesser` 0,35 → 0,5. |
| "cortou a palavra" | Ponta da fala comida: tire o `corte_exato` daquele lado ou aumente a folga do take; em último caso `OFF_DB` -49 → -52. |

## Entrega da revisão (formato)

1. O MP4 (`01-audio-revisao.mp4`), a duração total e o loudness ("49,1 s · -11,1 LUFS · pico -1,4 dB").
2. **Uma tabela só**, numerada pelas frases montadas (o mesmo número que aparece no MP4): `n · A1/A2 · texto (como foi falado) · o que mudou`.
   Na primeira revisão, "o que mudou" é o take usado e onde a fala difere do roteiro; nas seguintes, o que mudou desde a última.
3. Embaixo, "Do roteiro, não gravado": as frases que faltaram, sem número.
4. "O que eu decidi sozinho": as escolhas duvidosas já aplicadas, cada uma com o jeito curto de mudar ("7 usa o último take").
5. A pergunta: está ok pra seguir pro storyboard ou o que ajustar, pelo número da frase.

## Ambiente

- Precisa de ffmpeg no PATH e, no Python, faster-whisper (modelo small), numpy e Pillow
  (`pip install faster-whisper numpy pillow`). Se faltar algo, ofereça instalar.
- Rode os scripts com `python` (ou `python3`). No Windows, se o Python não achar os pacotes instalados, tente `python -E -P`;
  se os acentos saírem quebrados no terminal, acrescente `-X utf8` (os arquivos gerados ficam certos de qualquer jeito).
- Os scripts carregam o WAV inteiro na memória, o que é tranquilo até uns 10 minutos de gravação. Pra gravação muito longa,
  transcreva por trechos e monte em partes.
- Fontes da revisão em `assets/fonts` (Montserrat, licença OFL).
