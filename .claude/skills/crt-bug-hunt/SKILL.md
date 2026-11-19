---
name: crt-bug-hunt
description: Formato bug hunt do crt_code. Mostra 1 função Python com as linhas numeradas e pergunta "onde está o bug?". O teste falha, a câmera inocenta 1 a 3 suspeitos, dá zoom no culpado com trace, a linha é apagada e redigitada corrigida, e os testes passam. Use quando o usuário pedir "faz o próximo bug hunt", um bug hunt sobre um tema, ou quiser refazer um. Use junto com crt-nucleo (pipeline e checagens) e crt-pauta (escolha e número).
---

# crt-bug-hunt: o formato bug hunt

O modelo completo é `conteudos/bug-running-sum.py`. Copie a estrutura dele.

## Roteiro na tela (o motor faz tudo a partir do conteúdo)
| Etapa | Fala(s) | Tela |
|---|---|---|
| abertura | 4 falas: gancho, o que a função faz, o exemplo, PAUSA + "comenta o número da linha" | o código é digitado com a margem numerada; contagem regressiva |
| `teste` | 1 fala, terminando no resultado errado | `> funcao(entrada)`, executando, `[ FALHOU ]` com glitch e tremida |
| `s1`, `s2` (e `s3`) | 1 fala cada: "parece suspeito... mas está certo" | zoom na linha; o trecho fica em inverso fraco e a margem mostra `??`, que vira `ok` |
| `bug` | 2 falas: o trecho culpado; o porquê, com o trace | zoom com inverso forte e margem `!!`; depois `> passo_a_passo(...)` com o trace |
| `fix` | 2 falas: a correção; os testes, terminando em "Passou!" | zoom: a linha é apagada e redigitada à mão; depois os testes rolam e dão `[ PASSOU ]` |

## 1. Escolher o código
- **3 a 6 linhas no corpo**, além da assinatura, com **≤ 36 caracteres por linha**. A margem ocupa 3 colunas.
- **Zoom com a margem:** o trecho de cada suspeito e do bug precisa terminar até a **coluna ~31 do código** (3 da margem + coluna do trecho + tamanho + 2 ≤ ~34). Se passar, o zoom corta o começo da linha e a margem (`??`/`ok`/`!!`) fica fora do quadro.
  - Prefira nomes curtos nas linhas dos suspeitos. No BUG #03, `fileira` cortava o zoom e `row` resolveu.
- **1 bug real**, numa linha só, que se corrige mudando **só essa linha**.
- **O suspeito óbvio deve ser inocente.** O espectador vai apostar na linha "estranha" (`out[i - 1]`, `nums[:]`); o culpado é outra (`range(len(out))`). Essa é a graça do formato.
- Os suspeitos (1 a 3) aparecem na ordem em que a câmera visita. Nunca inclua a linha do bug entre eles.
- **Teste:** um input pequeno e didático em que o bug aparece de forma clara. A saída errada deve ser curta.
- Evite laços infinitos no código com bug: o `--testar` não tem timeout.

## 2. Campos do conteúdo
- `META`: `formato="bug_hunt"`, `serie="BUG"`, `numero` = o reservado na pauta, `titulo` (da pauta, sem LeetCode), `dificuldade`, `fonte`.
- `EXEMPLO`: `"<arquivo>.py  <entrada> -> <saída certa>"`, com ≤ ~38 caracteres.
- `DEF`: a assinatura (`"def running_sum(nums):"`). Ela vira a linha de status, com `[ ? ]` / `[ FALHOU ]` / `[ PASSOU ]`.
- `CODIGO`: o corpo, com indentação **relativa** (o 1º nível sem espaços; o laço interno com 4).
- `TESTE`: `cmd="funcao(args literais)"` e `res="-> <saída errada>  ESPERADO <certa>"`. O `trace` é opcional; sem ele, aparece "executando...".
- `SUSPEITAS`: `[(linha, "trecho"), ...]`, com a linha **numerada a partir de 1**, como na tela.
- `BUG`:
  - `linha` e `trecho`: o alvo do zoom;
  - `correcao`: a linha inteira corrigida, com a mesma indentação relativa;
  - `cmd`: ex.: `"passo_a_passo([1, 2, 3])"`;
  - `trace`: 2 a 3 quadros `("linha 1", "linha 2")`, com ≤ 38 caracteres e o `^` alinhado à coluna do elemento atual.
- `TESTES_OK`: `cmd="rodar_testes(funcao)"`; `trace` com 5 quadros de testes rolando (como buffer de 2 linhas); `res="-> 5/5 OK  ::  O(n)"`.
- `ABERTURA` (4 falas) e `RESOLUCAO` com as chaves `teste` (1 fala), `s1`/`s2`/`s3` (1 cada), `bug` (2) e `fix` (2). Cada fala é um par `(legenda do LOG, texto falado)`.
- `RES_PALAVRAS = {"teste": 3}`: o resultado do teste com várias palavras ("quatro, seis, nove"), para o FALHOU cair na 1ª.
- Teste: `referencia(...)`, `gerar_caso(rng)` (devolve uma **tupla** de argumentos), `confere` (opcional) e `CASOS_FIXOS` (tuplas).
  - Não há `ASSINATURA`: a função é montada a partir de `DEF`.

## 3. Teste (obrigatório)
`--testar` monta 2 funções a partir do código da tela:
- **com o bug** (`CODIGO`);
- **corrigida** (`CODIGO` com a linha do bug trocada por `correcao`).

O teste exige que:
- a corrigida passe em todos os casos;
- a com bug falhe em pelo menos 1;
- o `TESTE.cmd` dê exatamente o `res` mostrado;
- os trechos dos suspeitos e do bug estejam nas linhas indicadas.

Só siga com `TESTE OK`.

## 4. Narração (~140 a 150 palavras)
- **Gancho** com o número de linhas: "Esse código tem um bug escondido em quatro linhas. Você acha?"
- **PAUSA:** "Onde está o bug? Pausa... e comenta o número da linha." A legenda precisa conter `PAUSA`.
- **Suspeitos:** "Primeiro suspeito: a linha três, ... parece certo." Mantenha o tom de investigação.
- **Bug, fala 1:** "O bug está na linha dois: ...". Diga o número da linha, que é a resposta do comentário.
- **Bug, fala 2:** a consequência concreta, que o trace mostra ("out de menos um é o último elemento").
- **Fix:**
  - fala 1: a correção, dita enquanto a linha é redigitada. Precisa durar **≥ 3 s**: o motor apaga e redigita nesse tempo e passa para digitação de máquina se faltar tempo;
  - fala 2: termina em "Passou!".
- **Duração:** mire em **68 a 69 s** no `--extras`, com ~150 a 155 palavras.
  - A Aoede leu o BUG #01 **17% mais rápido** que a estimativa: um WAV de 50 s para 146 palavras. No quiz, a diferença foi de só 2%.
  - Com 66,3 s estimados, o encaixe precisou esticar todas as pausas ao máximo para chegar a 65,5 s.
  - Com folga no texto, o encaixe não precisa esticar nada.

## 5. Legendas e layout
- A grade do bug hunt tem ~40 colunas, então o LOG aceita **~30 caracteres por linha** (2 linhas).
  - Escreva legendas curtas, sem espaços dentro de colchetes (`OUT[I-1]`).
  - O motor dá erro se passar.
- O cabeçalho, a capa e o post já saem certos para o formato: capa com o código numerado e `> COMENTA A LINHA`; post com "Onde está o bug? Comenta o número da linha".

Depois disso, siga o pipeline da `crt-nucleo` a partir do passo 3. A narração segue a `crt-narracao` sem mudanças: os resultados se chamam `teste` e `fix` em vez de letras.
