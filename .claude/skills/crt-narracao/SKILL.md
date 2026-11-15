---
name: crt-narracao
description: Encaixa a narração do Google AI Studio (voz Aoede) num vídeo do crt_code já produzido e gera o video_com_narracao.mp4. Use quando o usuário avisar que salvou o WAV em entrada/, mandar um WAV de narração ou pedir para refazer a sincronia da voz.
---

# crt-narracao: encaixar o WAV e gerar o vídeo final

Pré-requisitos:
- o vídeo já foi produzido: existe `conteudos/<id>.py`, e na pauta ele está `produzido`;
- o WAV está em `entrada/<id>.wav`.

Se o usuário salvou com outro nome, renomeie para esse nome ou passe `--wav`.

## Passos
1. **Encaixar:**
   ```
   .\.venv\Scripts\python.exe engine\encaixar_narracao.py conteudos\<id>.py
   ```
   O script faz o seguinte:
   - detecta a fala pela energia (janelas de 10 ms, limiar −35 dB) e descarta os silêncios do começo e do fim;
   - liga os trechos de voz às falas (gancho, abertura e as 2 falas de cada opção), cortando nas pausas mais longas;
   - monta a linha do tempo pela fala real. O gancho entra em 0,3 s, há uma contagem regressiva depois da PAUSA e 0,6 s entre blocos. O FALHOU e o PASSOU caem na última palavra da 2ª fala;
   - se passar de 70 s, encurta as pausas. Em último caso, acelera até 1,10x com atempo e grava `saida/<id>/narracao_atempo.wav`;
   - grava `TEMPOS`, `NARRACAO` e `RES_T` no fim do conteúdo, entre marcadores. Rodar de novo substitui o bloco.
2. **Ler o relatório.** A coluna `real/estim.` deve ficar entre 0,65 e 1,5.
   - Uma fala marcada `<-- confira` indica que o TTS pulou ou juntou frases, ou que o limiar está ruim.
     - Pausas engolidas: tente `--limiar -32`.
     - Fala cortada em pedaços demais: tente `--limiar -38`.
   - Se o TTS **mudou o texto** (pulou uma frase), peça ao usuário para gerar de novo. Não invente o encaixe.
   - "ERRO: ... passa de 70 s mesmo a 1,10x": encurte as falas no conteúdo e no roteiro (`--extras`) e peça um novo WAV.
   - Se o FALHOU precisar cair antes (resultado de 2 palavras, ex.: "zero, zero"), ponha `RES_PALAVRAS = {"B": 2}` no conteúdo e rode de novo. Para um ajuste fino, edite o `RES_T` gerado.
3. **Conferir a imagem com os tempos reais:** `--stills auto` gera 1 folha de conferência.
   - Os zooms precisam caber nas falas.
   - O FALHOU e o PASSOU devem cair perto do fim da 2ª fala.
4. **Safe zone:** `--checar` (0 pixels fora).
5. **Render final:** `.\.venv\Scripts\python.exe engine\gerar_video_crt.py conteudos\<id>.py --workers 8`, em segundo plano.
   - Saem `video_sem_narracao.mp4` e `video_com_narracao.mp4`.
   - A trilha baixa ~8 dB sob a voz e o master fica em −14 LUFS.
   - Confira no log a linha `loudness com narração: ~-14 LUFS`.
6. **Conferir o MP4 com voz:** 1080x1920, 60 fps, duração entre 65 e 70 s e AAC 48 kHz.
   - Diga onde a voz começa (~0,3 s) e onde termina (pouco antes da Cena 3).
7. **Commit** do `conteudos/<id>.py` (com o bloco de narração) e push.
8. **Entregar:**
   - envie `video_com_narracao.mp4` e lembre da capa e do `post.txt`;
   - quando o usuário avisar que postou, use a `crt-pauta` (`postado`).

## Detalhes úteis
- O texto falado de cada fala está no conteúdo, e o roteiro gerado separa os blocos por linha em branco. O TTS costuma fazer pausas mais longas nessas linhas, o que ajuda no encaixe.
- O motor usa `entrada/<id>.wav` ou, com atempo, o `NARRACAO_ARQUIVO` gravado no conteúdo.
- **Validação:** com WAVs sintéticos, o erro de fronteira foi ≤ 0,06 s, com e sem atempo.
- **1º WAV real** (QUIZ #01, AI Studio, Aoede, 24 kHz):
  - todas as falas ficaram entre 0,87 e 1,37 do estimado;
  - as 4 pausas mais longas do WAV são exatamente as trocas de bloco (as linhas em branco do roteiro);
  - as reticências também viram pausas longas, mas o alinhamento por número de palavras acerta mesmo assim.
- **Resultado medido:** quando a palavra do resultado vem isolada por uma pausa (ex.: "... O de N. Passou!"), o script mede o início dela direto no WAV e marca `(medido)` no relatório.
- **Cena 3:** o motor garante pelo menos 0,9 s entre o PASSOU e a Cena 3, para o pulso e o acorde caberem.
