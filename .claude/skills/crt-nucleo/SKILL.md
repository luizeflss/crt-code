---
name: crt-nucleo
description: Núcleo de produção dos vídeos do crt_code (TikTok, terminal CRT P3 âmbar, 65 a 70 s). Use sempre que for produzir, refazer ou conferir um vídeo de qualquer formato (quiz, bug hunt, saída misteriosa, antes e depois). Traz as regras fixas, o pipeline com o motor, as checagens obrigatórias e a entrega. Carregue junto com a skill do formato (ex.: crt-quiz) e a crt-pauta.
---

# crt-nucleo: como um vídeo do crt_code é feito

O motor é `engine/gerar_video_crt.py` e cada vídeo é um arquivo `conteudos/<id>.py`. Não edite o motor para fazer um vídeo; edite só o conteúdo. Referências longas: `docs/STYLE.md` (estética) e `docs/model.md` (layout e cenas). Onde elas divergirem do `CLAUDE.md`, vale o `CLAUDE.md`.

## Regras fixas (todas já embutidas no motor; não contorne)
- **65 a 70 s.** O motor dá erro fora disso. Ajuste o **texto** das falas, não as constantes.
- **Gancho no segundo 0,3**: é a 1ª fala da `ABERTURA`.
  - Curto (5 a 9 palavras), com tensão: "Três destes ... mentem pra você."
- **Sem "LeetCode" na tela.** O cabeçalho é `SÉRIE #NN :: DIFICULDADE :: PYTHON`.
  - O `titulo` fala do bug ou do tema.
  - O LeetCode aparece só em `META["fonte"]` e numa hashtag.
- **Pedido de comentário** na fala da PAUSA: "Pausa... escolhe... e comenta: A, B, C ou D?"
- **Grade única** dentro da safe zone X 50–910 × Y 220–1590.
  - Código com **4 a 5 linhas por opção** (máx. 6) e **≤ 40 caracteres por linha**: quanto mais curto, maior a fonte.
  - `EXEMPLO` ≤ ~44 caracteres.
  - Linhas de trace ≤ ~36.
- **LOG:** no máximo 2 linhas de `colunas − 10` (~37) caracteres.
  - O motor dá erro se passar.
  - Escreva em MAIÚSCULAS, com números em algarismos.
- **Narração:** ~140 a 150 palavras no total.
  - O texto falado tem os números **por extenso**.
  - O LOG é a versão curta, em algarismos.

## Pipeline de um vídeo (siga em ordem)
`C` = `conteudos/<id>.py`, `PY` = `.\.venv\Scripts\python.exe`, rodando da raiz do repositório.

1. **Pauta:** use a skill `crt-pauta`.
   - `PY engine\pauta.py proximo <formato>` escolhe o desafio.
   - `PY engine\pauta.py iniciar <id> [--letra X]` reserva o número e a letra.
2. **Conteúdo:** escreva `C` seguindo a skill do formato e o modelo `conteudos/quiz-two-sum.py`.
3. **Teste de verdade:** `PY engine\gerar_video_crt.py C --testar`.
   - Só a correta passa em tudo.
   - Cada incorreta falha **exatamente** no `cmd` mostrado, com o `res` mostrado.
   - Corrija até aparecer `TESTE OK`.
4. **Extras e duração:** `PY engine\gerar_video_crt.py C --extras` gera o roteiro, o `post.txt` e a capa.
   - A 1ª linha mostra a duração estimada; ela precisa ficar entre 65,5 e 70 s.
   - **Mire em 68 a 69 s.** Nos 3 primeiros WAVs, a Aoede leu 2%, 17% e 12% mais rápido que a estimativa.
   - Com folga no texto, o encaixe não precisa esticar as pausas.
5. **Conferência visual (1 folha por vídeo):** `PY engine\gerar_video_crt.py C --stills auto`.
   - Depois, abra **só** `saida/<id>/folha_conferencia.png`. Abra um still em tamanho cheio só se algo parecer errado.
   - Confira:
     - a abertura em zoom na série e no título;
     - a contagem regressiva;
     - o trecho do bug em vídeo inverso no meio de cada zoom (linha legível desde o começo);
     - o `^` do trace na coluna certa;
     - o glitch logo depois de cada FALHOU;
     - a onda e o bloom no PASSOU;
     - as letras em voo sem blocos estourados;
     - o ícone redondo e de cor única;
     - `crt_code` e `> SEGUE PRO ...` no fim.
6. **Safe zone:** `PY engine\gerar_video_crt.py C --checar`. Precisa de **0 pixels fora**. Pode rodar em segundo plano.
7. **Render:** `PY engine\gerar_video_crt.py C`, em segundo plano (~4,5 min com 8 processos). Gera o vídeo e refaz os extras.
   - O padrão usa até 8 processos, limitado a ~1 GB de RAM livre por processo.
   - Se der `MemoryError` ou `malloc failed`, rode de novo com `--workers 4`. Isso acontece quando há jogos ou o navegador abertos.
   - Enquanto renderiza, escreva o conteúdo do próximo vídeo do lote.
8. **Conferir o MP4:** confirme 1080x1920, 60 fps, nº de frames = duração × 60 e áudio AAC 48 kHz.
   ```
   PY -c "import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())"
   <ffmpeg> -hide_banner -i saida/<id>/video_sem_narracao.mp4 -map 0:v:0 -c copy -f null -
   ```
9. **Fechar:**
   - `PY engine\pauta.py produzido <id>`;
   - commit de `conteudos/<id>.py` e `pauta.json`, e push.
10. **Entregar ao usuário:**
    - envie o vídeo, a capa e a folha de conferência;
    - informe o caminho de `saida/<id>/roteiro_google_ai_studio.txt`;
    - lembre de salvar o WAV como `entrada/<id>.wav`.

    Quando o WAV chegar, use a skill `crt-narracao`.

## Mexeu no motor? Rode a regressão do quiz
O motor atende vários formatos. Uma mudança feita para um formato não pode alterar os outros.
- Depois de mexer, rode para **cada vídeo de referência** (um por formato; ver `engine/regressao/`):
  ```
  PY engine\regressao.py conteudos\quiz-two-sum.py
  PY engine\regressao.py conteudos\bug-running-sum.py
  PY engine\regressao.py conteudos\saida-grade-copiada.py
  ```
  Os 3 hashes (frames do `draw()`, stills com CRT e trilha) precisam ser **idênticos**. Cada rodada leva ~1 a 2 min.
- Se a mudança **deve** alterar um vídeo (correção visual de propósito), confira a folha de conferência dele e regrave a referência com `--salvar`. Explique o motivo no commit.
- Mudanças só de um formato ficam atrás de `FORMATO == ...` ou em parâmetros por bloco (ex.: `zmin`).
- Cada formato novo ganha um vídeo de referência com `--salvar`.

## Lote
- São 2 a 3 vídeos por sessão.
- Renderize um em segundo plano enquanto escreve e testa o próximo.
- Não rode dois renders completos ao mesmo tempo: cada um usa 8 processos.

## Armadilhas já conhecidas
- **Commits no PowerShell 5.1:** aspas na mensagem quebram os argumentos. Escreva a mensagem num arquivo e use `git commit -F arquivo`.
- **Saída do motor no PowerShell:** não use `| Select-Object -First N`. Ele fecha o pipe e mata o processo no meio. Para filtrar, use `| Select-String "padrão"`.
- **Python 3.15:** o cache de inteiros pequenos vai além de 1000, então `int("1000") is 1000` dá `True`. Para exemplos de `is`, use strings montadas em tempo de execução.
- **Recuo como bug:** no `focus`, inclua os espaços: `"        seen[x] = i"`.
- **Câmera:** o `focus` precisa estar literalmente na linha indicada. O motor dá erro se não estiver.
- **Saídas:** `saida/` e `entrada/` ficam fora do git. Versione só o conteúdo e a pauta.
- **Grade justa demais:** se a grade ocupar exatamente 860 px, o glifo da última coluna passa de x = 910 e o `--checar` falha. O layout do bug hunt reserva 16 px de folga.
- **Heredoc no Git Bash:** sequências como `\n` e `\` no fim de linha se perdem dentro de heredocs com Python. Para editar código com isso, use a ferramenta Edit.
