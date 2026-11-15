---
name: crt-quiz
description: Formato quiz do crt_code. São 4 opções de código Python (3 incorretas com bugs sutis e 1 correta, testadas de verdade), resolvidas com zoom no bug, trace no console e FALHOU/PASSOU. Use quando o usuário pedir "faz o próximo quiz", um quiz sobre um tema ou desafio, ou quiser refazer um quiz. Use junto com crt-nucleo (pipeline e checagens) e crt-pauta (escolha, número e letra).
---

# crt-quiz: o formato quiz

O modelo completo é `conteudos/quiz-two-sum.py`. Copie a estrutura dele.

## 1. Desenhar as 4 opções
- **Quase iguais entre si**, para obrigar a ler: mesmo esqueleto, mudando 1 detalhe.
- Bons bugs:
  - condição de parada;
  - `<` vs `<=`;
  - recuo de `return` ou de uma atribuição;
  - inserir antes de procurar;
  - índice 0 falsy (`if d.get(k):`);
  - esquecer o último elemento;
  - olhar só para um lado;
  - `abs()`;
  - `% 10`.
- Evite laços infinitos nas incorretas: o `--testar` não tem timeout.
- **A correta resolve por último.** `ORDEM` = 3 incorretas e depois a correta.
- **A letra da correta vem da pauta** (`pauta.py iniciar` sugere). Monte as opções para que essa letra seja a correta.
- Cada opção tem **4 a 5 linhas** (máx. 6) e **≤ 40 caracteres**. O código é o corpo de `def opcao_x(<ASSINATURA>):`.
- **Cada incorreta falha num input diferente e didático.** De preferência, um deles é o `EXEMPLO` do cabeçalho.

## 2. Campos de cada opção
- `mark`: as linhas que ganham `>` e brilho quando a opção está em foco (a linha do bug; na correta, as 2 linhas-chave).
- `focus`: `[(linha, "trecho exato")]`, o alvo da câmera.
  - Na incorreta, 1 alvo: o trecho do bug. No recuo errado, inclua os espaços.
  - Na correta, **2 alvos, na ordem do código**: a câmera faz pan do 1º para o 2º.
- `trace` (incorreta): 2 a 3 quadros `("linha 1", "linha 2")` da execução no input de `cmd`.
  - O `^` fica alinhado à coluna do elemento atual. Em `"nums: [2, 7, 11, 15]"`, o 1º elemento está na coluna 7.
  - Cada linha tem ≤ ~36 caracteres.
- `trace` (correta): 5 quadros de testes rolando, como buffer de 2 linhas (`"[3,2,4], 6     -> [1, 2]  OK"`).
- `cmd`:
  - incorreta: `opcao_x(<args literais>)`; o `--testar` executa esta chamada;
  - correta: `rodar_testes(opcao_x)`.
- `res`:
  - incorreta: `"-> <repr da saída errada>  ESPERADO <repr da certa>"`. Se a saída for uma exceção, escreva `"-> KeyError: 'c'  ESPERADO False"`.
  - correta: `"-> 5/5 OK  ::  O(n)"`.

  O `--testar` confere que o `res` começa com a saída real e termina com a esperada.

## 3. Teste (obrigatório)
O conteúdo define:
- `ASSINATURA = "nums, target"`;
- `referencia(...)`: a implementação óbvia e correta;
- `gerar_caso(rng)`: entradas aleatórias **válidas para o enunciado** (ex.: exatamente 1 solução) e pequenas, para os bugs aparecerem;
- `confere(saida, caso)`, se houver mais de uma resposta válida (ex.: a ordem dos índices);
- `CASOS_FIXOS`: os exemplos do vídeo e as bordas.

Rode `--testar` e aceite o resultado só com `TESTE OK`. Num erro, corrija o `res` ou o `cmd`, ou repense a pegadinha. Nunca force o resultado.

## 4. Roteiro (falas)
- São 2 listas: `ABERTURA` e `RESOLUCAO`. Cada fala é um par `(legenda do LOG, texto falado)`.
- Total de **~140 a 150 palavras**:
  - abertura com ~45 a 50 palavras;
  - cada opção com ~22 a 28 palavras.

### Abertura (4 falas)
1. **Gancho** (5 a 9 palavras), com tensão.
2. O desafio em 1 frase: o que a função recebe e devolve.
3. O exemplo, lido por extenso.
4. A PAUSA. A legenda precisa conter `PAUSA` e o pedido: "Só uma dessas quatro funciona. Pausa... escolhe... e comenta: A, B, C ou D?"

### Opções (2 falas cada)
- **Incorreta:**
  - fala 1 = **o bug**: o que a linha em destaque faz de errado, dito durante o zoom;
  - fala 2 = **o teste**: a entrada e o resultado errado, **terminando na palavra do resultado** ("...e ela devolve None.").
- **Correta:**
  - fala 1 = as 2 linhas-chave, **na ordem do código**;
  - fala 2 = a complexidade, terminando em **"Passou!"**.
- O resultado com mais de 1 palavra (ex.: "zero, zero") vai em `RES_PALAVRAS = {"B": 2}`, para o FALHOU cair no começo dele.

### Texto falado vs. legenda
- O texto falado tem números por extenso e termos em inglês do jeito que se fala ("seen ponto get", "O de N").
- A legenda tem algarismos e o código (`SEEN.GET`, `O(N)`, `[2,7,11,15]`).

## 5. Cabeçalho e post
- `META`: `id` = o id da pauta; `serie="QUIZ"`; `numero` = o reservado na pauta; `titulo` = o título da pauta (≤ ~30 caracteres, pode ser pergunta); `dificuldade="FÁCIL"` ou `"MÉDIO"`; `fonte` = o nome do LeetCode ou "python".
- `EXEMPLO`: `"<arquivo>.py  <entrada> -> <saída>"` (≤ ~44 caracteres).
- Opcionais:
  - `POST_TEXTO`, para trocar a legenda padrão;
  - `POST_TAGS`, com hashtags extras;
  - `CAPA_CHAMADA`, padrão `"> COMENTA A LETRA"`.

Depois disso, siga o pipeline da `crt-nucleo` a partir do passo 3.
