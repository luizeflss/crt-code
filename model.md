# PROMPT MESTRE v3: GERADOR DE VÍDEOS DE DESAFIOS PYTHON (ESTILO CRT P3 AMBER)

> **Instrução de Uso:** Copie todo o conteúdo abaixo da linha divisória e cole no Claude, junto com o `STYLE.md`. A **única** informação que você precisa alterar a cada novo vídeo é o **DESAFIO_ALVO** logo no início (exemplo: `"LeetCode 1 - Two Sum"`, `"LeetCode 20 - Valid Parentheses"`).
> **Atalho:** se tiver o `gerar_video_crt.py` de um vídeo anterior, anexe-o também. O Claude reaproveita o motor e troca só o bloco de conteúdo.

**O que mudou na v2:**
- Safe zones remedidas num print real do TikTok.
- Grade única com tamanho automático, que preenche a área útil.
- LOG ancorado no limite de baixo.
- Ícone final gerado com proporção real e numa cor só.
- **v2.1:** o final não limpa mais a tela. As letras do último frame voam e se reorganizam no ícone, que depois vira binário.
- Checagens obrigatórias antes de entregar.
- Regras de duração da narração.

**O que mudou na v3: explicações dinâmicas (seção 4).**
- A câmera (tamanho da grade) faz push-in até o trecho do bug, que acende em vídeo inverso. Na correta, faz um pan entre as linhas-chave.
- O console mostra a execução passo a passo (trace) em vez de "executando...".
- Contagem regressiva no "pausa e escolhe".
- No FALHOU: caracteres corrompidos e tremida de sincronismo do CRT.
- Varredura do feixe a cada troca de bloco e pulso de bloom com onda de brilho no PASSOU.
- Sons para cada movimento.
- O roteiro passa a ter **2 frases por opção**: a 1ª é o bug, durante o zoom; a 2ª é o teste, durante a execução.

---

### 🎯 VARIÁVEL DE ENTRADA (ALTERE APENAS AQUI)
**DESAFIO_ALVO:** `[INSIRA O DESAFIO DO LEETCODE OU TEMA PYTHON AQUI]`

---

### 🧠 PAPEL E OBJETIVO
Você é um Engenheiro de Software Sênior, Criador de Conteúdo Técnico e Diretor de Arte especialista em estética de terminais antigos (CRT P3 Amber).

Pesquise o **DESAFIO_ALVO** em Python e elabore um quiz técnico com 4 opções de código: 3 incorretas e 1 correta. As incorretas têm bugs sutis, pegadinhas ou falhas de complexidade.

Depois, entregue os arquivos de um vídeo vertical de 60 segundos (TikTok/Reels/Shorts):
1. **`roteiro_google_ai_studio.txt`:** roteiro exclusivo para a narração no Google AI Studio.
2. **`gerar_video_crt.py`:** script Python autossuficiente que renderiza o vídeo completo em `.mp4` (1080x1920, 60 fps, 60 s), sem a voz da narradora. Inclui todos os efeitos visuais CRT e os efeitos sonoros sintetizados (teclado mecânico, bips de erro e de sucesso, hum do monitor).
3. **O próprio vídeo renderizado** (`video_desafio_sem_narracao.mp4`), se você tiver ambiente para executar o script.

---

### 📐 1. LAYOUT E "TIKTOK SAFE ZONES" (CRÍTICO)

As margens abaixo foram medidas num print real do app. O vídeo aparece em escala de cerca de 0,92:
- A barra de busca e as abas terminam em Y ≈ 200.
- A legenda do post começa em Y ≈ 1735.
- Os botões da direita ocupam X ≥ ~907, só a partir de Y ≈ 900.

| Margem | Valor | Área útil |
|---|---|---|
| `TOP_SAFE` | `220px` | conteúdo a partir de Y = 220 |
| `BOTTOM_SAFE` | `330px` | conteúdo até Y = 1590 |
| `LEFT_SAFE` | `50px` | conteúdo a partir de X = 50 |
| `RIGHT_SAFE` | `170px` | conteúdo até X = 910 |

**Regras de preenchimento.** A v1 deixava faixas vazias enormes; nada de fonte pequena "boiando" no meio:
1. **Uma única grade de caracteres** para cabeçalho, código e LOG, com o mesmo tamanho de célula (proporção 1:2) e a mesma fonte.
2. **Tamanho de célula automático.** O script calcula o **maior** `cw` que cabe na área útil, ao mesmo tempo:
   - **na largura:** a maior linha entre o código + 2 de recuo, o cabeçalho, o comando/resultado, as linhas de trace e o título de status;
   - **na altura:** todas as linhas (incluindo as **4 linhas do console**) + as folgas mínimas.

   Teto: `cw = 22px`. Com opções de 4 a 5 linhas, o resultado fica em torno de `cw ≈ 18,5px`, cerca de 46 colunas e fonte ~46px.
3. **Ancoragem.**
   - O cabeçalho começa no topo da área útil (Y ≈ 230, com folga de 10px para os acentos).
   - A faixa LOG **termina** no limite de baixo (Y ≈ 1584, com folga para cedilha e vírgula).
   - As 4 opções e o **console** ficam no meio, e a sobra vertical é **distribuída** nas folgas (pesos: cabeçalho→opções 1,5; entre opções 1,0; opções→console 1,2; console→LOG 1,2).
   - O console tem 4 linhas: comando `> ...`, trace (2 linhas) e resultado.
4. **Código enxuto:** **4 a 5 linhas por opção** (máximo 6) e **no máximo ~40 caracteres por linha**. Quanto mais curto, maior a fonte.
5. **Checagem automática obrigatória.** Renderize a luminância de todos os frames (passo de 3 a 5 frames) e confirme que nenhum pixel aceso sai do retângulo X 50–910 × Y 220–1590. Corrija até dar **0 violações**.

---

### 🖥️ 2. DIRETRIZES VISUAIS E DE ESTILO (ESTÉTICA CRT P3 AMBER)
Tudo na tela deve parecer um monitor monocromático CRT dos anos 1970/80 com fósforo **P3 Âmbar**.

**Paleta (rampa de fósforo; o desenho é feito em luminância e mapeado nesta rampa):**

| Uso | Cor |
|---|---|
| Vidro apagado (fundo) | `#0A0602` |
| Âmbar escuro (dim, separadores, pontilhados, opções fora de foco) | `#6E4008` |
| Âmbar médio (texto normal, código) | `#EB9814` |
| Âmbar brilhante (**destaques**: títulos, linhas marcadas, LOG, cursor, ícone final) | `#FFD866` |
| Superexposto (flashes curtos) | `#FFF4CC` |

**Vídeo inverso:** nas tags `[ LOG ]`, `[ FALHOU ]` e `[ PASSOU ]`, desenhe um retângulo sólido em `#FFB82E` e corte as letras na cor do fundo. Os colchetes viram o próprio bloco aceso.

**Pós-processamento CRT (obrigatório em todos os frames):**
- **Fonte:** `VT323`, baixada automaticamente, com fallback monoespaçado.
- **Afterglow:** o fósforo decai com τ = 0,1 s, calculado de forma determinística.
- **Vidro:** curvatura leve em barril, máscara de tubo arredondada e vinheta.
- **Bloom:** em duas escalas.
- **Scanlines:** a cada 3 px, mais finas onde está claro.
- **Detalhes:** flicker ~1 %, ruído fino e um reflexo leve no vidro.

---

### 📋 3. ESTRUTURA FIXA DO CABEÇALHO E RODAPÉ
Durante as Cenas 1 e 2 (0 s a 52 s), o cabeçalho e o rodapé ficam fixos.

**CABEÇALHO (4 linhas, topo da área útil):**
```text
LEETCODE [NÚMERO] :: [DIFICULDADE] :: PYTHON
=============================================   (régua com a largura toda da grade)
[arquivo.py]  [exemplo 1 -> saída]  [exemplo 2 -> saída]
[PERGUNTA DIRETA EM MAIÚSCULAS?]
```
A linha 3 precisa caber na grade (≤ ~44 caracteres). Use os exemplos mais didáticos, de preferência o que derruba uma das opções.

**RODAPÉ, FAIXA DE LOG (3 linhas, colada no limite de baixo da área útil):**
- Linha tracejada em âmbar escuro com a largura toda da grade.
- A tag `[ LOG ]` em vídeo inverso, seguida de `>` e da legenda em MAIÚSCULAS, digitada palavra por palavra no ritmo da narração.
- **Máximo de 2 linhas**, cada uma com `colunas − 10` caracteres (≈ 34). O script deve **falhar com erro** se uma legenda não couber. Escreva legendas curtas, com números em algarismo (`-1`, `IV`, `O(N)`).

---

### 🎬 4. CRONOGRAMA E ESTRUTURA NARRATIVA DO VÍDEO (60 SEGUNDOS)

Pesquise o desafio e crie as 4 opções com estas regras:
- **Pegadinhas parecidas:** as opções devem ser quase iguais entre si, para o espectador precisar ler de verdade. Bons tipos de bug: condição de parada, `<` vs `<=`, recuo de `return`, esquecer o último elemento, olhar só para um lado, `abs()`, falta de `% 10`.
- **Teste de verdade:** escreva as 4 funções num arquivo e rode-as contra uma implementação de referência em milhares de entradas (aleatórias e de borda). Confirme que só a correta passa em tudo e que cada incorreta falha **exatamente** no input mostrado no vídeo, com a saída mostrada.
- **Varie a letra da correta** entre vídeos (A, B, C ou D).

#### **CENA 1: O Enunciado e as 4 Opções (00:00 a 00:16)**
- O CRT liga (ponto → linha → tela), com relé e *degauss*.
- O cabeçalho é digitado rapidamente, com ticks de teletipo.
- As 4 opções aparecem listadas, cada uma com o título, o preenchimento com pontos e o status em aberto: `OPÇÃO A .............. [ ? ]`.
- Abaixo da lista fica o prompt `> █` com o cursor piscando.
- **Contagem regressiva:** a partir da legenda que contém "PAUSA" até 16 s, o console mostra `AGUARDANDO RESPOSTA` e a barra `[#######...] 3s`, que esvazia. Os segundos aparecem em brilho alto, cada um com uma tecla pesada, sobre o pulso grave de contagem.
- **Narração/LOG:** lê o desafio, explica o que a função retorna e desafia o espectador a pausar. A última frase da cena precisa conter "Pausa... e escolhe".

#### **CENA 2: A Resolução Dinâmica (00:16 a 00:52)**
- **Regra de ordem:** descarte **as 3 incorretas primeiro** e deixe **a correta por último**, seja qual for a letra.
- **4 blocos de ~9 s** (16 s, 25 s, 34 s e 43 s). Cada bloco tem **duas legendas** (duas frases da narração), e a dinâmica segue essas frases:

| Momento | Tela | Som |
|---|---|---|
| **Início do bloco** | A **varredura do feixe** (faixa clara descendo, 0,28 s) marca a troca. A opção em foco acende, as outras ficam a ~30 %, e as linhas `mark` ganham `>` e brilho alto. | relé + "zip" agudo |
| **1ª frase: o bug** (T + 0,35 s até o início da 2ª legenda) | **Push-in:** a grade cresce (zoom 1,45× a 2,1×) até o trecho `focus`, que acende em **vídeo inverso** com flash na chegada. Com 2 trechos, a câmera **segura no 1º e faz um pan até o 2º**. Na volta, **pull-out** para a tela inteira. | sopro de filtro subindo no push-in e descendo no pull-out; bip duplo de "trava no alvo" |
| **2ª frase: o teste** | O comando é digitado à mão: `> opcao_a('aabb')`. Se faltar tempo, vira digitação de máquina. Em seguida, o **trace** roda no console, quadro a quadro: ponteiro `^` andando pela entrada e estado das variáveis. | teclas; tick + blip por quadro do trace |
| **Resultado (`res_t`)**, na palavra do resultado | Incorreta: `[ FALHOU ]` em vídeo inverso com flash, linha `-> 1   ESPERADO -1`, **caracteres corrompidos** no código (`#%@/`) por 0,3 s e **tremida de sincronismo** do CRT (deslocamento horizontal ondulado de até 6 px, 0,35 s). Correta: `[ PASSOU ]`, **onda de brilho** descendo pelas linhas do código, **pulso de bloom** (0,9 s) e nova varredura do feixe. | FALHOU: bip grave + estática. PASSOU: acorde maior |

- **Na correta**, o trace são os **testes rolando** no console, como um buffer de 2 linhas, e depois `-> 5/5 OK :: O(n)`. O `[ PASSOU ]` aparece ~1 s antes do fim da cena, perto de 00:51.
- **Regras da câmera.** Seguem o STYLE.md, em que a câmera é o tamanho da grade:
  - O texto é **redesenhado** em fonte do tamanho da célula, nunca ampliado como imagem, para ficar nítido em qualquer zoom.
  - O mundo é recortado no viewport (área útil acima do LOG). O **LOG fica fora da câmera**, como linha de status.
  - **Enquadramento:** se o trecho cabe na janela, alinha pela **margem esquerda**, para a linha ser lida desde o começo. Se não cabe, encosta o trecho à direita.
  - A câmera nunca mostra fora do mundo; o centro é limitado.
  - Easing *easeInOutCubic* de 0,45 s em cada movimento.
  - **Durante o movimento, o afterglow fica curto** (τ ≈ 0,02 s); senão a página inteira empilha cópias e vira borrão.
  - Se não houver tempo para 2 alvos, a câmera usa só o 1º; se não houver tempo nem para 1, não faz zoom.
- **Tempo do bloco, calculado no script a partir de `SUBS` e `res_t`:**
  - o zoom vai de T + 0,35 s até o início da 2ª legenda do bloco;
  - o comando começa 0,3 s depois do pull-out;
  - o trace ocupa o intervalo entre o Enter e o `res_t`, reservando ~0,32 s por quadro;
  - se faltar tempo, o pull-out é antecipado.

#### **CENA 3: A Tela Vira o Ícone, Sem Voz (00:52 a 01:00)**
- Não há narração; a voz termina antes de 00:52.
- **Não há clear screen.** O **último frame da Cena 2 se transforma no ícone de usuário**: as letras que estão na tela se reorganizam e formam o ícone. É o "momento de transformação" do STYLE.md, o único em que caracteres saem da grade.
  1. **Captura (52,0 s):** o script desenha o último frame em modo de captura e registra cada caractere visível: posição, letra, brilho e tamanho de célula. As letras das tags em vídeo inverso também entram, acesas. Também registra os retângulos inversos.
  2. **Congelamento (52,0 a 52,35 s):** a tela fica parada.
     - Os blocos acesos das tags inversas (`[ LOG ]`, `[ FALHOU ]`, `[ PASSOU ]`) **descarregam** até apagar.
     - Os **enfeites** (pontilhados das opções, régua `====`, tracejado do LOG, ou seja, trechos só de `. - =`) apagam no lugar.
     - Áudio: corte seco de tudo, um relé e um estalo grave.
  3. **Voo (52,35 a ~55,3 s):** cada letra real voa para uma célula do ícone.
     - A **ordem de leitura** das letras (linha a linha) é ligada à ordem de leitura das células. O cabeçalho vira o alto da cabeça e o LOG vira a base dos ombros, então o ícone formado "lê" o texto da tela.
     - As letras decolam escalonadas em ~1,7 s, cada voo dura ~1,25 s com *easeInOutCubic* e um arco lateral aleatório de até ±70 px.
     - No caminho a letra **encolhe** do tamanho da grade até o tamanho da célula do ícone (fontes intermediárias a cada 0,5 px) e sobe até ~78 % de brilho. O afterglow cria o rastro de cometa sozinho.
     - Ao **pousar**, a letra dá um flash de 0,06 s e fica no brilho dos destaques.
     - A trajetória é presa dentro da safe zone (folga extra no topo para acentos).
     - Áudio: sopro de ruído com filtro *ladder* subindo durante o voo e ticks de partícula a cada pouso.
  4. **Ajuste da quantidade:** escolha o tamanho de célula do ícone (entre 10 e 16 px) que gere o **maior número de células sem passar do número de letras**.
     - As letras que sobrarem, espalhadas por igual, **evaporam afundando** no lugar.
     - Se faltar letra, algumas se duplicam.
  5. **Onda binária (~55,55 a 56,4 s):** com o ícone formado, uma onda de cima para baixo **vira cada letra no seu bit** de `crt_code`, com flash curto e ticks de teletipo. Assim o final bate com a foto de perfil. A flag `ICON_BINARY = False` desliga a onda e mantém o ícone feito das letras do código.
- **Forma do ícone:** gerada proceduralmente (não use ASCII art fixa):
  - **Proporção real.** Desenhe a forma em **pixels** e só depois amostre na grade (células 1:2), para a cabeça sair redonda e não oval:
    - largura total ~620 px, centralizada em X = 540;
    - cabeça: círculo com diâmetro de ~48 % da largura;
    - pescoço: ~7 % da largura;
    - ombros: cúpula de superelipse (expoente ~2,6) com a largura total e altura de ~40 % da largura.

    O ícone fica quase quadrado (~620 × 600 px).
  - **Amostragem:** células na proporção 1:2, com supersampling de 4×4. A célula entra se a cobertura for ≥ 45 %. O tamanho da célula sai do passo 4 acima (normalmente 13 a 15 px).
  - **Bits finais:** os bits ASCII da palavra `crt_code`, em sequência (`01100011 01110010 ...`), na ordem de leitura.
  - **Cor única:** no fim, todos os caracteres ficam na **mesma cor dos destaques** (`#FFD866`). Nada de `0` escuro e `1` claro. Só flashes curtíssimos no pouso e na virada.
  - **Trilha:** um pad analógico com arpejo crescente começa junto com o voo.
- **Nome:** abaixo do ícone, centralizado, é digitado `crt_code █` em fonte grande e brilho alto, a partir de ~56,6 s. O cursor pisca até 01:00.

Prévia da forma (versão binária final, com células de 13 px). Numa grade 1:2 ela fica redonda; no editor de texto parece esticada, e isso é normal:
```text
                   0110001101
                1100100111010001
              01111101100011011011
             1101100100011001010110
             0011011100100111010001
            011111011000110110111101
             1001000110010101100011
             0111001001110100010111
              11011000110110111101
               100100011001010110
                 00110111001001
                      1101

              00010111110110001101
        10111101100100011001010110001101
     11001001110100010111110110001101101111
   011001000110010101100011011100100111010001
  01111101100011011011110110010001100101011000
 1101110010011101000101111101100011011011110110
 0100011001010110001101110010011101000101111101
100011011011110110010001100101011000110111001001
110100010111110110001101101111011001000110010101
100011011100100111010001011111011000110110111101
```

---

### 📦 5. FORMATO DOS ARQUIVOS QUE VOCÊ DEVE ENTREGAR

#### **ARQUIVO 1: `roteiro_google_ai_studio.txt`**
1. **System Instructions / Direção de Voz:**
   - Voz feminina em pt-BR, jovem, confiante e técnica, com ritmo ágil e sem soar robótica.
   - Termos em inglês pronunciados em inglês.
   - Números por extenso.
   - Como ler os exemplos (soletrar `I V`, `a a b b`).
   - Reticências = pausa curta; linha em branco = respiração entre blocos.
   - Tom de pegadinha nas erradas e "Passou!" com energia.
   - Voz sugerida: Aoede, Leda ou Kore.
   - Dica: baixar o WAV direto do AI Studio, sem gravar a tela.
2. **Texto limpo para gerar o áudio**, em 5 blocos separados por linha em branco (enunciado + 4 opções).
   - **Duração:** o TTS costuma ler mais rápido do que o previsto (~45 s para um texto "de 52 s"). Escreva **~140–150 palavras** no total, com o enunciado em ~40–45 palavras e cada opção em ~22–28 palavras.
   - **Cada opção tem exatamente 2 frases**, porque a câmera segue esse ritmo:
     - **frase 1 = o bug** (o que a linha em destaque faz de errado), dita durante o zoom;
     - **frase 2 = o teste** (a entrada e o resultado errado), dita enquanto o comando e o trace rodam, terminando na palavra do resultado.
   - **Na correta:**
     - **frase 1** cita as 2 linhas-chave **na ordem em que aparecem no código**, porque a câmera faz pan de uma para a outra;
     - **frase 2** traz a complexidade e termina em "Passou!".
   - O enunciado termina em "Pausa... e escolhe", que dispara a contagem regressiva.
   - O "Passou!" é a última palavra.
3. **Tabela de sincronia:** cada frase com seu tempo no vídeo e o que acontece na tela (incluindo o instante de cada `[ FALHOU ]` e do `[ PASSOU ]`).

#### **ARQUIVO 2: `gerar_video_crt.py`**
Script 100% completo e autônomo (`numpy`, `Pillow`, `scipy`, `imageio[ffmpeg]`) que:
1. **Concentra todo o conteúdo num único bloco no topo:**
   - `HEADER`;
   - `OPTIONS`, com os campos:
     - `code`, `ok` e `mark`;
     - **`focus`**: lista `[(linha, "trecho exato")]` com 1 ou 2 alvos da câmera. Na incorreta, é o trecho do bug (no recuo errado, inclua os espaços: `"    return -1"`). Na correta, são as 2 linhas-chave.
     - **`trace`**: 2 a 3 quadros `("linha 1", "linha 2")` da execução no input de `cmd`, com o ponteiro `^` alinhado à coluna do caractere atual (ex.: `"s: aabb"` / `"    ^  find('a', 2) -> -1"`). Na correta, são 5 quadros com os testes rolando (`"'aabb'   -> -1   OK"`).
     - `cmd`, `res` e `res_t`.

     O script deve **falhar com erro** se um `focus` não for encontrado na linha indicada.
   - `RESOLVE`: ordem e tempos;
   - `SUBS`: legendas no formato `(início, fim, texto, fim_da_fala)`, com **2 legendas por opção** (o início da 2ª define o pull-out da câmera);
   - **parâmetros de dinâmica:** `CAM_EASE`, `CAM_ZMIN/ZMAX`, `GLITCH_DUR`, `JOLT_DUR/JOLT_PX`, `SWEEP_DUR`, `SURGE_DUR`;
   - `NARRACAO`: trechos do WAV → tempo no vídeo.

   Trocar de desafio = editar só esse bloco.
2. **Renderiza** em 1080x1920 a 60 fps, com o layout automático da seção 1 e o ícone procedural da Cena 3.
3. **Aplica** o pipeline CRT P3 da seção 2.
4. **Sintetiza a trilha** com `numpy`:
   - hum de 60 Hz, ventoinha e um flyback quase inaudível;
   - drone sub-grave com *wow* de fita;
   - relé e degauss;
   - cliques de teclado *buckling-spring*, com Enter mais pesado;
   - ticks de teletipo;
   - bip grave em onda quadrada + estática de sincronismo no FALHOU;
   - acorde maior com filtro *ladder* no PASSOU (o único acorde maior do vídeo);
   - sopro de câmera com filtro varrendo no push-in/pull-out, bip duplo ao travar no alvo e tick + blip por quadro do trace;
   - "zip" agudo e curto na varredura do feixe e uma tecla pesada a cada segundo da contagem regressiva;
   - corte digital a zero aos 52 s, com relé e estalo da descarga;
   - sopro filtrado durante o voo das letras, ticks de partícula a cada pouso e ticks de teletipo na onda binária;
   - pad e arpejo no fim.

   A trilha é mixada em −21 LUFS (sem voz), deixando espaço para a narração.
5. **Narração opcional:** se o WAV da narração existir na pasta, encaixa os trechos segundo a tabela `NARRACAO`. A trilha baixa ~8 dB sob a voz, o master fica em −14 LUFS, e o script gera também `video_desafio_com_narracao.mp4`.
6. **Opções de execução:**
   - `--stills 14,24,51,59` gera PNGs de conferência antes do render completo;
   - `--workers N` renderiza em paralelo, em segmentos de 5 s com aquecimento do afterglow.
7. **Saídas:** salva `video_desafio_sem_narracao.mp4` (e, com voz, `video_desafio_com_narracao.mp4`).

---

### ✅ 6. CHECAGENS ANTES DE ENTREGAR
1. As 4 opções foram testadas contra uma referência: só a correta passa, e cada incorreta falha exatamente no input e com a saída mostrados.
2. Safe zone: **0 pixels** fora de X 50–910 × Y 220–1590 em todos os frames.
3. Nenhuma legenda do LOG passa de 2 linhas.
4. Os stills foram conferidos visualmente:
   - **14 s, ~24 s e ~51 s:** layout preenchido, foco e `>` nas linhas certas; contagem regressiva visível aos 14 s.
   - **No meio de cada zoom** (~T + 1,5 s): trecho do bug em vídeo inverso, linha legível desde o início, sem borrão de afterglow. Na opção com 2 alvos, confira também o 2º alvo.
   - **Durante o trace** (~`res_t` − 1 s): ponteiro `^` na coluna certa.
   - **Logo após cada FALHOU** (~`res_t` + 0,08 s): glitch nos caracteres e tremida.
   - **No PASSOU:** onda de brilho e pulso de bloom.
   - **52,25 / 52,9 / 53,5 / 54,2 s:** a transformação mostra letras em voo, sem blocos estourados.
   - **55,4 / 56 / 59,5 s:** o ícone formado com as letras, a onda binária e o final redondo e de cor única.
   - A checagem de safe zone **inclui os frames da transformação**.
5. O `ffprobe` confirma 1080x1920, 3600 frames, 60,0 s e áudio AAC 48 kHz.

---

### 🎙️ 7. QUANDO A NARRAÇÃO CHEGAR (2ª ETAPA)
O usuário vai mandar o WAV gerado no AI Studio. Então:
1. **Detecte as frases** pela energia do sinal (janelas de 10 ms, limiar ~ −32 a −38 dB do pico) e identifique os 5 blocos pelas pausas maiores. Descarte o silêncio do começo e do fim, que aparece em gravações de tela.
2. **Encaixe cada bloco** na sua janela: enunciado de 0,45 a 15,95 s; opções a partir de 16,25 / 25,2 / 34,25 / 43,2 s; voz terminando até ~51,3 s.
   - Se o bloco sobrar, encurte **só as pausas entre frases**, proporcionalmente e com mínimo de 0,10 s. Nunca acelere a voz.
   - Se faltar, deixe a sobra no fim do bloco.
3. **Ressincronize** `SUBS` e `res_t`:
   - mantenha 2 legendas por opção, com a 2ª começando na frase do teste, porque a câmera volta ali;
   - cada `[ FALHOU ]` cai na palavra do resultado ("devolve um", "dá menos um");
   - o `[ PASSOU ]` cai no "Passou!", perto de 50,5–51,0 s.

   Os tempos de zoom, comando e trace são recalculados sozinhos.
4. **Renderize de novo** e confirme onde a voz começa e termina no vídeo final.
