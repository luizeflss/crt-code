# crt_code — contexto do projeto

Fábrica de vídeos curtos para o perfil **`crt_code`** no TikTok: um canal "dark" (sem rosto) com desafios de Python, na estética de um terminal **CRT P3 âmbar**. Cada vídeo é renderizado inteiro por um script Python (imagem, efeitos e trilha sintetizada). A narração vem de um WAV gravado à parte.

Converse com o usuário em **português do Brasil**.

## Meta do canal
- **10 a 15 vídeos por semana** (cerca de 2 por dia).
- Objetivo: **monetizar** pelo Creator Rewards Program. Para isso o vídeo precisa:
  - ter **mais de 1 min**;
  - ser original.
- A conta também precisa chegar a 10 mil seguidores e 100 mil views em 30 dias.

## Decisões em vigor (prevalecem sobre `docs/model.md`)
O `docs/model.md` (Prompt Mestre v3) ainda descreve vídeos de 60,0 s com "LEETCODE" no cabeçalho. **Onde houver conflito, vale esta lista:**

| Tema | Decisão |
|---|---|
| Duração | **65 a 70 s**, em todos os formatos. Vídeos de 60,0 s **não** monetizam |
| Gancho | uma frase de gancho **já no segundo 0**. O CRT liga em ~0,3 s |
| Título na tela | **sem "LeetCode"**. Fala do bug ou do tema, com série numerada (ex.: `BUG #07`). O LeetCode é só fonte |
| Comentário | antes da revelação, a narração pede "comenta A, B, C ou D" |
| Narração | Google AI Studio, voz **Aoede** (feminina, pt-BR). O usuário baixa o WAV direto do AI Studio e o coloca em `entrada/`. A ElevenLabs foi descartada |
| Capa | gerada pelo script, no estilo CRT, em 1080x1920 |
| Legenda do post | `post.txt` gerado junto com o vídeo, com SEO: "python iniciante", "erro comum python", "entrevista de programação" |
| Sessões | um lote de **2 a 3 vídeos por sessão**. No máximo 1 folha de frames de conferência por vídeo |
| Git | **commit e push a cada etapa concluída** (repositório privado no GitHub) |

## Formatos (mesma estética, 65 a 70 s)
1. **Quiz**: 4 opções, 3 incorretas e 1 correta, testadas de verdade. É o formato do motor atual.
2. **Bug hunt** (pronto; skill `crt-bug-hunt`): 1 função com as linhas numeradas e a pergunta "onde está o bug? comenta a linha". O vídeo segue esta ordem:
   1. o teste falha;
   2. 1 a 3 suspeitos são inocentados (`??` → `ok`);
   3. zoom no culpado (`!!`) com trace;
   4. a linha é apagada e redigitada;
   5. os testes dão PASSOU.

   Usa 1 rodada só, com investigação, em vez de 2 rodadas.
3. **Saída misteriosa** (pronto; skill `crt-saida-misteriosa`): "o que este código imprime?", com 4 saídas como opções. O vídeo segue esta ordem:
   1. trace variável por variável: ponteiro na linha, zoom e variáveis no console;
   2. as 3 erradas são riscadas;
   3. o programa roda de verdade e acende a certa (PASSOU);
   4. lição com a linha corrigida.
4. **Antes e depois / TURBO** (pronto; skill `crt-antes-depois`): a versão lenta contra a rápida.
   - O cronômetro corre em tempo real e mostra **tempos medidos de verdade** (`--medir`).
   - O espectador chuta "quantas vezes mais rápido" entre 4 faixas A-D, e o placar acende a certa.

"Erros de iniciante" é um **tema de série**, não um formato: entra em qualquer um dos quatro. Na pauta, é o campo `tema_serie`.

## Estrutura do repositório
```
CLAUDE.md                        # este arquivo
.claude/skills/<nome>/SKILL.md   # skills: crt-nucleo, crt-quiz, crt-bug-hunt, crt-saida-misteriosa, crt-antes-depois, crt-narracao, crt-pauta
engine/regressao.py              # confere que mudanças no motor não alteram os vídeos de referência
engine/gerar_video_crt.py        # motor (genérico; lê o conteúdo de conteudos/<id>.py)
engine/encaixar_narracao.py      # WAV do AI Studio -> TEMPOS/NARRACAO no conteúdo
engine/pauta.py                  # lê/atualiza o pauta.json (proximo, iniciar, produzido, postado)
engine/VT323-Regular.ttf         # fonte (OFL)
conteudos/<id>.py                # conteúdo de cada vídeo (versionado; refaz o vídeo a qualquer hora)
pauta.json                       # banco de desafios + status
docs/STYLE.md                    # estética CRT (referência visual e sonora)
docs/model.md                    # Prompt Mestre v3 (layout, cenas, checagens)
docs/PASSAGEM_DE_BASTAO.md       # decisões e ordem de construção
entrada/                         # WAVs do AI Studio        (fora do git)
saida/<id>/                      # vídeo, capa, post.txt, roteiro   (fora do git)
requirements.txt
```

## Ambiente (Windows, Ryzen 7 5700G)
- O Python é o **3.15**, num venv local em `.venv/`, fora do git. O ffmpeg vem do pacote `imageio-ffmpeg`.
- Instalação:
  ```
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  ```
- Uso, a partir da raiz do repositório (`C` = `conteudos\<id>.py`):
  ```
  .\.venv\Scripts\python.exe engine\gerar_video_crt.py C --testar           # 4 opções x referência
  .\.venv\Scripts\python.exe engine\gerar_video_crt.py C --extras           # roteiro, post.txt, capa
  .\.venv\Scripts\python.exe engine\gerar_video_crt.py C --stills auto      # stills padrão + folha_conferencia.png
  .\.venv\Scripts\python.exe engine\encaixar_narracao.py C                  # encaixa entrada\<id>.wav
  .\.venv\Scripts\python.exe engine\gerar_video_crt.py C --checar           # safe zone em todos os frames
  .\.venv\Scripts\python.exe engine\gerar_video_crt.py C --workers 8        # vídeo completo + extras
  ```
- Tudo sai em `saida/<id>/`:
  - `video_sem_narracao.mp4` e `video_com_narracao.mp4`;
  - `capa.png`, `post.txt` e `roteiro_google_ai_studio.txt`;
  - `stills/` e `folha_conferencia.png`.
- O render completo usa até 8 processos (núcleos físicos), limitado a ~1 GB de RAM livre por processo. Se der `MemoryError`, rode com `--workers 4`.
- Cada still aquece o afterglow com 45 frames antes de salvar.
- No PowerShell, não passe a saída do motor por `Select-Object -First`: isso mata o processo.
- O motor procura a fonte ao lado do script (`engine/`).

## Arquivo de conteúdo (`conteudos/<id>.py`)
O motor é genérico e escolhe o formato por `META["formato"]`. Fazer um vídeo novo = escrever um arquivo destes. Modelos:
- `conteudos/quiz-two-sum.py` (quiz);
- `conteudos/bug-running-sum.py` (bug hunt);
- `conteudos/saida-grade-copiada.py` (saída misteriosa);
- `conteudos/turbo-in-lista-vs-set.py` (antes e depois; os tempos vêm do `--medir`).

Os campos abaixo são os do quiz; os dos outros formatos estão na skill de cada um.

Ao mexer no motor, rode `engine/regressao.py` em cada vídeo de referência (`quiz-two-sum`, `bug-running-sum`, `saida-grade-copiada`, `turbo-in-lista-vs-set`). Os hashes de frames, CRT e áudio não podem mudar (ver a skill `crt-nucleo`).

Campos:
- `META`: `id`, `formato`, `serie`, `numero`, `titulo`, `dificuldade` e `fonte`.
  - O cabeçalho vira `QUIZ #01 :: FÁCIL :: PYTHON` / régua / `EXEMPLO` / `titulo`.
- `EXEMPLO`: a linha 3 do cabeçalho (≤ ~44 caracteres).
- `OPTIONS`: 4 opções com `code`, `ok`, `mark`, `focus`, `trace`, `cmd` e `res`.
  - O motor dá erro se um `focus` não estiver na linha.
- `ORDEM`: as 3 incorretas e a correta por último.
- `ABERTURA`: as falas `(legenda do LOG, texto falado)`.
  - A 1ª fala é o **gancho**, no segundo 0,3.
  - A última fala tem `PAUSA` e o pedido de comentário.
- `RESOLUCAO[L]`: 2 falas por opção. A 1ª é o bug, durante o zoom; a 2ª é o teste e termina no resultado.
- Teste (`--testar`):
  - `ASSINATURA`, `referencia`, `gerar_caso(rng)`, `confere(saida, caso)` e `CASOS_FIXOS`;
  - as funções são montadas a partir do **código mostrado na tela**.
- Depois que o WAV chega, entram também:
  - `TEMPOS`: `(início, fim)` de cada fala no vídeo;
  - `NARRACAO`: trechos do WAV → vídeo;
  - `RES_T` (opcional): o instante exato do resultado.

**Os tempos são derivados das falas.** `SUBS`, `RESOLVE`, `res_t`, `SCENE3_T` e a duração não são escritos à mão.
- Sem `TEMPOS`, o motor estima o tempo de cada fala a 0,345 s por palavra, mais as pausas.
- A duração é `SCENE3_T + 7,5 s`, com mínimo de 65,5 s. O motor dá erro se sair de 65 a 70 s; nesse caso, ajuste o texto.
- **Mire em 68 a 69 s no `--extras`** (~150 palavras). A Aoede costuma ler 2% a 17% mais rápido que a estimativa; com folga no texto, o encaixe não precisa esticar as pausas.
- As legendas do LOG têm no máximo 2 linhas de `colunas − 10` caracteres. O motor dá erro se passar.

Abertura e fim:
- O CRT liga em 0,3 s.
- A câmera abre perto da série, faz pan até o título (digitado devagar) e dá pull-out quando o gancho termina.
- No fim, depois de `crt_code`, aparece digitado `> SEGUE PRO <SÉRIE> #<n+1>`.

## Pauta (`pauta.json`)
- `meta`: as séries e seus próximos números, as letras corretas já usadas e as regras de escolha.
- `desafios`: a lista, em ordem de prioridade dentro de cada formato. Campos:
  - `id`: também é o nome da pasta em `saida/`;
  - `formato`: `quiz` | `bug_hunt` | `saida_misteriosa` | `antes_depois`;
  - `tema_serie` (pode ser `null`), `titulo` (sem número), `gancho`, `fonte`, `dificuldade`, `ideia`;
  - `letra_correta` e `numero`: preenchidos na produção;
  - `status`: `pendente` → `em_producao` → `produzido` → `postado`, com as datas `produzido_em` e `postado_em`.
- **Sempre altere a pauta pelo `engine/pauta.py`** (skill `crt-pauta`):
  - `proximo <formato>`;
  - `iniciar <id>`: reserva o número e a letra, diferente das 2 últimas;
  - `produzido <id>`;
  - `postado <id>`.

  Faça commit a cada mudança de status.

## Fluxo de produção (alvo)
1. O usuário pede: "faz o próximo quiz" (ou bug hunt, saída misteriosa, antes e depois).
2. Claude entrega em `saida/<id>/`:
   - o roteiro do AI Studio;
   - o vídeo sem voz;
   - a capa;
   - o `post.txt`.

   A pauta fica como `produzido`.
3. O usuário gera a voz (Aoede), salva o WAV em `entrada/` e avisa.
4. Claude encaixa a voz e gera o vídeo final em `saida/<id>/`.
5. O usuário agenda no TikTok Studio e avisa. A pauta fica como `postado` (commit).

## Lições aprendidas (não repetir erros)
- **Narração:**
  - O TTS lê em ~45 s um texto "de 52 s". Conte ~140 a 150 palavras para cada 50 s de fala e **recalcule para 65 a 70 s**.
  - **Cada opção tem 2 frases.** A 1ª é o bug, dita durante o zoom. A 2ª é o teste, dita durante a execução e terminando na palavra do resultado.
- **Encaixe da voz:**
  - Detecte as frases pela energia (janelas de 10 ms, limiar de −32 a −38 dB) e descarte o silêncio do começo e do fim.
  - **Calcule as janelas dos blocos pela fala real**, ajustando `RESOLVE` e `SCENE3_T`.
  - Se faltar tempo, encurte as pausas. Em último caso, acelere até 1,10x com `atempo`.
  - FALHOU e PASSOU caem na palavra do resultado.
- **Safe zone:** 0 pixels acesos fora de X 50–910 × Y 220–1590, **incluindo a transformação final**. Cuidado com acentos no topo e com letras "afundando" perto do LOG.
- **LOG:** no máximo 2 linhas, cada uma com `colunas − 10` caracteres. O script dá erro se passar.
- **Câmera:**
  - Abre o enquadramento para mostrar a linha desde o começo, quando possível (`z_fit`).
  - Durante o movimento, o afterglow fica curto (τ 0,022).
- **Quiz:**
  - Teste as 4 opções contra uma referência em milhares de entradas. Cada incorreta precisa falhar **exatamente** no input mostrado.
  - Varie a letra correta entre vídeos.
- **Antes e depois:** os tempos do cronômetro são **medidos de verdade** nesta máquina, nunca inventados.

## Estado da construção (`docs/PASSAGEM_DE_BASTAO.md`, seção 5)
- [x] 0. Dependências + render de teste no Windows
- [x] 1. Estrutura do repositório, `CLAUDE.md`, `pauta.json`
- [x] 2. Motor:
  - 65 a 70 s;
  - gancho;
  - título por série;
  - capa automática;
  - `post.txt`;
  - testado com 1 quiz (`quiz-two-sum`, QUIZ #01).
- [x] 3. Skills `crt-nucleo`, `crt-quiz`, `crt-narracao`, `crt-pauta`, mais `encaixar_narracao.py` e `pauta.py`. O encaixe foi validado com WAV sintético e com o 1º WAV real (QUIZ #01).
- [x] 4. Um formato por vez, cada um com motor, skill e 1 vídeo de teste:
  - [x] bug hunt (`bug-running-sum`, BUG #01);
  - [x] saída misteriosa (`saida-grade-copiada`, SAÍDA #01);
  - [x] antes e depois (`turbo-in-lista-vs-set`, TURBO #01).

**A construção terminou.** As próximas sessões são de produção: "faz o próximo quiz", "faz 3 vídeos, um de cada formato", etc. (skills `crt-nucleo` + a do formato + `crt-pauta`).

## Vídeos já produzidos
| Vídeo | Formato | Correta | Duração | Narração | Status |
|---|---|---|---|---|---|
| `quiz-two-sum` (QUIZ #01) | quiz | A | 67,5 s | sim | postado |
| `bug-running-sum` (BUG #01) | bug hunt | — | 65,5 s | sim | postado |
| `saida-grade-copiada` (SAÍDA #01) | saída misteriosa | B | 65,5 s | sim | postado |
| `turbo-in-lista-vs-set` (TURBO #01) | antes e depois | D | 65,5 s | sim | postado |
| `quiz-valid-parentheses` (QUIZ #02) | quiz | C | 67,8 s | sim | postado |
| `bug-default-mutavel` (BUG #02) | bug hunt | — | 67,5 s | sim | postado |
| `saida-lambda-no-loop` (SAÍDA #02) | saída misteriosa | A | 65,5 s | sim | postado |
| `turbo-fib-cache` (TURBO #02) | antes e depois | B | 67,3 s | sim | postado |
| `quiz-best-time-stock` (QUIZ #03) | quiz | D | 69,0 s (estimada) | não | produzido |
| `bug-reverse-string` (BUG #03) | bug hunt | — | 68,2 s (estimada) | não | produzido |
| `saida-mais-igual-lista` (SAÍDA #03) | saída misteriosa | C | 68,75 s (estimada) | não | produzido |
| `turbo-contains-duplicate` (TURBO #03) | antes e depois | B | 68,3 s (estimada) | não | produzido |

Notas do lote 2 (2026-11-15):
- QUIZ #02 usa 7 linhas por opção (o dicionário `par` não cabia junto da pilha em 6). A fonte fica um pouco menor; a folha ficou legível.
- BUG #02 (argumento padrão mutável): o `--testar` mostra só 1 chamada. Os `CASOS_FIXOS` chamam `pedido("pão")` e `pedido("sal")` antes, então o `pedido("ovo")` da tela é a 3ª chamada com a lista padrão. Use o mesmo truque para bugs que dependem de chamadas anteriores.
- TURBO #02: `fib(38)` levou 2,87 s com a máquina livre. **Rode o `--medir` sem render em segundo plano**: com 8 processos renderizando, os tempos saem inflados.
- Narração do lote 2 (2026-11-17): a Aoede leu 4% a 12% mais rápido que a estimativa. Com o navegador e o Discord abertos, rodar folhas e render juntos deu `MemoryError`; renderize sozinho, com `--workers 6`.
- O `encaixar_narracao.py` agora calcula a Cena 3 como o motor. Antes, na saída misteriosa e no TURBO, ele supunha o resultado na última fala (a lição) e podia aprovar um vídeo que o motor recusava (Cena 3 em 54,8 s, mín. 55,0).

Notas do lote 3 (2026-11-19). Foram 4 vídeos, um de cada formato, a pedido do usuário; a narração ainda não chegou.
- **QUIZ #03** (LeetCode 121). As 3 erradas são:
  - A: `min(precos)` da lista inteira, que vende antes de comprar (é o gancho);
  - B: o lucro sem `max`, que é sobrescrito (`[2,9,1] -> -1`);
  - C: `menor = p`, que só compara com ontem (`[1,5,9] -> 4`).

  Calcular o lucro antes ou depois de atualizar o menor dá o mesmo resultado: **não** use a troca de ordem como bug.
- **BUG #03.** A pauta pedia o `s = s[::-1]` do LeetCode 344, mas o `--testar` compara o **valor de retorno**: uma função in-place que devolve None não mostra o bug.
  - O vídeo usa o mesmo erro na variável do `for` (LeetCode 832, `row = row[::-1]`), e a imagem volta igual.
  - Com o nome `fileira`, o zoom dos suspeitos cortava a margem `??`; `row` resolveu. A regra está na skill `crt-bug-hunt`.
- **SAÍDA #03.** `y += [3]` muda a mesma lista e `y = y + [4]` cria outra, então a saída é `[1, 2, 3]`.
  - Na fala, evite "A B é...": soa como as letras "A, B". Use "B é a pegadinha".
- **TURBO #03.** 10 mil números sem repetido (o pior caso da versão lenta): 2,98 s contra 0,115 ms, ou 26012x. As faixas vão por década a partir de 10 mil x, e a correta é B.
- **Capa (motor):**
  - o acento de maiúscula na 2ª linha do título (Ó, Ã, Ú) invadia a 1ª. A capa já postada da SAÍDA #02 tem o defeito. Agora essa linha ganha 30 px de folga;
  - a etiqueta "SAÍDA" perdia o acento do Í. Agora a caixa em inverso sobe 22 px quando a etiqueta tem acento.

  Sem acento, a capa fica idêntica. A regressão não cobre a capa e continua idêntica.
- **Render:** `--workers 6` com 1 processo de stills, `--checar` ou regressão em paralelo rodou sem `MemoryError`, com ~6,6 GB livres. O `--medir` rodou com a máquina parada.

Os vídeos finais estão em `saida/<id>/video_com_narracao.mp4`, fora do git; o conteúdo de `conteudos/` permite refazê-los. Quando o usuário avisar que postou, rode `pauta.py postado <id>`.

**Sessões:** no máximo 3 vídeos por sessão (pedido do usuário). Ao fim de uma sessão, registre aqui o estado.
