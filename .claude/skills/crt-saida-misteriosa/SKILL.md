---
name: crt-saida-misteriosa
description: Formato saída misteriosa do crt_code. Mostra um programa Python curto e pergunta "o que imprime?", com 4 saídas como opções A-D. O trace variável por variável é o destaque; depois as erradas são riscadas, o programa roda de verdade, a saída real acende a correta (PASSOU) e uma lição mostra a correção. Use quando o usuário pedir "faz a próxima saída misteriosa", um "o que esse código imprime" sobre um tema, ou quiser refazer um. Use junto com crt-nucleo (pipeline e checagens) e crt-pauta (escolha, número e letra).
---

# crt-saida-misteriosa: o formato "o que imprime?"

O modelo completo é `conteudos/saida-grade-copiada.py`. Copie a estrutura dele.

## Roteiro na tela (o motor faz tudo a partir do conteúdo)
| Etapa | Fala | Tela |
|---|---|---|
| abertura | 4 falas: gancho, o contexto, "qual das 4 aparece?", PAUSA + "comenta A, B, C ou D" | o programa é digitado e as 4 saídas são listadas; contagem regressiva |
| `passo1..N` (2 a 4) | 1 fala cada | o ponteiro `>` vai para a linha; zoom com o trecho em inverso; no console, `> trace <arquivo>` e 2 linhas de variáveis |
| `elimina` | 1 fala | as 3 erradas são riscadas na ordem de `ELIMINA`: glitch e depois `x` apagado |
| `revela` | 1 fala, terminando em "Passou!" | `> python <arquivo>`; o console imprime a saída real; a letra certa acende em inverso (PASSOU, bloom e acorde) |
| `licao` (opcional) | 1 fala | a linha corrigida é digitada no console, seguida da saída nova |

## 1. Escolher o programa
- **2 a 5 linhas**, de nível de módulo, com **≤ 36 caracteres por linha**. Um `print` no fim.
- **Uma pegadinha clássica** em que a intuição erra:
  - aliasing (`[[0]*3]*3`, `a = b = []`, `+=` em lista);
  - closure tardia;
  - `round` do banqueiro;
  - `bool` é `int`;
  - chaves `1`/`True`/`1.0`;
  - gerador esgotado;
  - `finally` que sobrescreve o retorno;
  - `UnboundLocalError`.
- **4 saídas, cada uma com ≤ 34 caracteres:**
  - a correta;
  - **a "óbvia"**, que quase todo mundo marcaria;
  - 2 plausíveis.

  Se o programa der erro, a saída é como o Python mostra: `"UnboundLocalError: ..."`.
- **A letra correta vem da pauta** (`pauta.py iniciar`).
- **Atenção à versão do Python (3.15):** o `--testar` roda de verdade. Exemplo: `int("1000") is 1000` dá `True` nesta versão.

## 2. Campos do conteúdo
- `META`: `formato="saida_misteriosa"`, `serie="SAÍDA"`, `numero` e `titulo` (da pauta), `dificuldade`, `fonte`.
- `EXEMPLO`: `"<arquivo>.py  o que sai no print(...)?"`, com ≤ ~38 caracteres.
- `CODIGO`: as linhas do programa.
- `OPCOES = {"A": ..., "B": ..., "C": ..., "D": ...}` e `CORRETA`.
- `PASSOS`: lista de `dict(linha=N, trecho="...", vars=("linha 1", "linha 2"))`.
  - A linha é numerada a partir de 1.
  - As **variáveis devem ter ≤ ~28 caracteres**: o zoom se ajusta para mostrá-las inteiras, e linhas longas deixam o zoom quase em 1x.
  - **Confira cada valor rodando de verdade.**
- `ELIMINA`: as 3 letras erradas, na ordem em que a fala da eliminação as cita.
- `RODAR = dict(cmd="python grade.py")`. Opcional: `TRACE_CMD` (padrão `trace <arquivo>`).
- `LICAO = dict(linha=N, correcao="...", saida="...")`: a linha trocada e o que o programa passa a imprimir. O `--testar` confere.
- `ABERTURA` (4 falas) e `RESOLUCAO` com `passo1..N`, `elimina`, `revela` e `licao`, **1 fala cada**.

## 3. Teste (obrigatório)
`--testar` faz duas execuções:
- roda o `CODIGO` e confere que a saída real é **exatamente** `OPCOES[CORRETA]` e diferente das outras 3;
- roda o programa com a `LICAO` aplicada e confere a saída mostrada.

Ele também confere que os trechos dos passos estão nas linhas. Só siga com `TESTE OK`.

## 4. Narração (~150 palavras; mire em 68 a 69 s no `--extras`)
- **Gancho:** sem entregar a resposta. "Três linhas de Python... e quase todo mundo erra a saída." Evite "mudei uma, mudaram três".
- **PAUSA:** "Pausa... escolhe... e comenta: A, B, C ou D?"
- **Passos:** explicam o mecanismo, não a resposta. "Vezes três não cria três listas... cria três referências pra mesma."
- **Elimina:** cita as letras na ordem de `ELIMINA` e diz por que a "óbvia" engana.
- **Revela:** "Rodando de verdade... <o que a saída mostra>. É a letra B. Passou!" A última palavra é "Passou!".
- **Lição:** como fazer certo, em 1 frase.

## 5. Legendas e layout
- A grade tem ~40 colunas, então o LOG aceita **~30 caracteres por linha** (2 linhas). O motor dá erro se passar.
- **Capa:** o programa e as 4 saídas, com `> COMENTA A LETRA`.
- **Post:** "O que esse código imprime? Comenta A, B, C ou D".

Depois disso, siga o pipeline da `crt-nucleo` a partir do passo 3. A narração segue a `crt-narracao`; o resultado se chama `revela`.
