# Mix final: voz + música + efeitos sonoros

Use quando a voz já foi aprovada e o vídeo está sendo montado. A voz final (`voz_final.wav`) já sai em -11 LUFS
com pico ~-1,4 dB; o mix não deve mexer nela.

## Música

- **Uma trilha só, contínua do começo ao fim** (quando a pessoa curtir uma trilha, mantenha até o fim).
- Prepare a trilha normalizada em **-20 LUFS**, com fade in de 0,15 s e fade out de ~1,3 s no fim do vídeo:
  `ffmpeg -i musica.mp3 -t <duração> -af "afade=t=in:st=0:d=0.15,afade=t=out:st=<duração-1.3>:d=1.3,loudnorm=I=-20:TP=-2:LRA=11" -ar 48000 -ac 2 trilha.wav`
- No HyperFrames: `data-volume="0.8"` na trilha.

### Carve (abrir espaço pra voz na música)

Em vez de abaixar a música inteira (ducking), o **carve** tira da música só as frequências onde a voz mora
(400 Hz, 1,6 kHz, 2,5 kHz…) e abaixa um pouco o nível enquanto tem voz.

- HyperFrames: `node "%USERPROFILE%\.claude\skills\hyperframes-audio\scripts\carve.mjs" --comp index.html --bed <id da música> --voice <id da voz> --strength 0.3 --core <pasta com node_modules/@hyperframes/core>`
  - O `@hyperframes/core` fica no `node_modules` de qualquer projeto HyperFrames: aponte `--core` pra pasta do projeto.
  - Rode antes com `--dry-run` pra ver as faixas e o "floor".
- **Força 0,3**: abre espaço (-5 a -7 dB nas faixas da voz) e abaixa no máximo ~7 dB. A trilha continua presente.
  - Não use o padrão 0,8: com voz quase contínua, a música some o vídeo inteiro (floor de -19 dB).
- Se o `index.html` é gerado por script (build.py), salve os 3 atributos que o carve escreve (`data-fx-carve`, `data-fx-chain`,
  `data-automation`) num JSON e reaplique no build. Senão o próximo build apaga o carve.
- No Premiere, o equivalente é **Som essencial → Música → Atenuação automática (ducking)** com redução de 6–8 dB,
  ou a faixa de música com EQ cortando 1–3 kHz.

## Efeitos sonoros

- Sempre abaixo da voz: volume 0,2–0,45 (whoosh 0,2–0,3; pop/clique 0,3–0,4; impacto 0,25–0,45).
- Cada SFX recortado e normalizado em pico -3 dB antes de entrar (o volume do clipe faz o resto).
- Dois SFX não podem cair no mesmo quadro com a mesma fonte (o HyperFrames acusa mídia duplicada). Desloque 2 quadros.

## Master e conferência

- Limitador de pico verdadeiro no master em **-1 dBFS** (HyperFrames: `data-fx-chain` com `truepeak` ceiling -1).
- Conferir o MP4 final: `ffmpeg -hide_banner -nostats -i final.mp4 -af ebur128=peak=true -f null -`
  → alvo **~-11 LUFS integrado** (ou o volume que a pessoa escolheu) e pico ≤ -1 dB.
