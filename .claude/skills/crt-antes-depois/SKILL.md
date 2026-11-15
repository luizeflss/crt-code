---
name: crt-antes-depois
description: Formato antes e depois (série TURBO) do crt_code. Mostra a versão lenta e a rápida do mesmo código Python, com cronômetro em tempo real e tempos MEDIDOS DE VERDADE nesta máquina. O espectador chuta "quantas vezes mais rápido" entre 4 faixas A-D, e o placar acende a certa. Use quando o usuário pedir "faz o próximo antes e depois / turbo", uma comparação de desempenho, ou quiser refazer um. Use junto com crt-nucleo (pipeline e checagens) e crt-pauta (escolha, número e letra).
---

# crt-antes-depois: o formato TURBO

O modelo completo é `conteudos/turbo-in-lista-vs-set.py`. Copie a estrutura dele.

**Regra de ouro:** nenhum tempo é inventado.
- O código mostrado na tela é exatamente o código medido.
- O motor recusa renderizar sem `MEDICAO`, que só o `--medir` grava.

## Roteiro na tela (o motor faz tudo a partir do conteúdo)
| Etapa | Fala(s) | Tela |
|---|---|---|
| abertura | 4 falas: gancho (sem entregar o número), o teste, "quantas vezes mais rápido?", PAUSA + "comenta A, B, C ou D" | preparo, ANTES, DEPOIS e as 4 faixas; contagem regressiva |
| `antes` | 2 falas: por que é lenta (zoom); a execução, terminando no tempo | zoom no trecho lento; `> python busca.py antes`; cronômetro **em tempo real** com barra; para em `-> 2.73 s` na última palavra; a tag do título vira `2.73 s` |
| `depois` | 2 falas: por que é rápida (zoom); a execução | zoom no trecho rápido; o cronômetro mal sai do zero: `-> 1.40 ms` |
| `placar` | 1 fala, terminando em "Passou!" | `ANTES 2.73 s`, `DEPOIS 1.40 ms`, `-> 1942x MAIS RÁPIDO`; a faixa certa acende em inverso (PASSOU) e as outras apagam |
| `licao` (opcional) | 1 fala | um comentário digitado no console (`# busca repetida? use set`) |

## 1. Escolher a comparação
- **Mesmo resultado nas duas versões**, calculado na variável `RESULTADO` (padrão: `n`). O `--testar` confere.
- **Código curto:**
  - `PREPARO` (1 a 2 linhas): os dados; não conta no tempo;
  - `ANTES` e `DEPOIS` (1 a 3 linhas cada, ≤ 36 caracteres; a tela recua 2 colunas).
- **Calibre o tamanho dos dados para a versão lenta levar ~2 a 3,5 s** nesta máquina. Assim o cronômetro corre em tempo real dentro da fala.
  - Se passar do tempo da fala, o motor acelera a contagem e escreve `(xN acelerado)` na tela. Evite.
  - Meça antes com um teste rápido e ajuste o N.
- **As 4 faixas** são `OPCOES = {"A": (min, max_exclusivo, "rótulo"), ...}`, em ordem crescente e sem sobreposição.
- **Letra certa:** a letra vem da pauta (`pauta.py iniciar`). Escolha as faixas para que a razão medida caia nela.
  - Ex.: correta D com ~2000x → `D: mais de 1000x`, `C: de 100x a 1000x` (a pegadinha).
  - Se a razão cair perto de uma fronteira, mude as fronteiras. Uma nova medição não pode trocar a faixa.

## 2. Pipeline específico (antes do pipeline da crt-nucleo)
1. Escreva o conteúdo **sem** os números na narração.
2. `PY engine\gerar_video_crt.py C --medir`: melhor de 3, nesta máquina. Corpos rápidos são repetidos até somar 0,25 s e o tempo é dividido. O resultado vai para o bloco `MEDICAO`, com a versão do Python, a CPU e a data.
3. `--testar`: confere o mesmo resultado, a medição e a razão na faixa CORRETA (e só nela).
4. **Agora escreva os números reais** na narração e nas legendas:
   - "quase três segundos";
   - "um vírgula quatro milésimo";
   - "quase duas mil vezes".

   Os números falados devem bater com os da tela.
5. Siga a `crt-nucleo` a partir do passo 4 (`--extras`).

Se medir de novo (outra máquina ou outra versão do Python), confira se a narração ainda bate com os números novos.

## 3. Campos do conteúdo
- `META`: `formato="antes_depois"`, `serie="TURBO"`, `numero` e `titulo` (da pauta), `dificuldade`, `fonte`.
- `EXEMPLO`: `"busca.py  25 mil buscas em 25 mil itens"`, com ≤ ~40 caracteres.
- `PREPARO`, `ANTES`, `DEPOIS` e `RESULTADO`.
- `FOCO_ANTES` e `FOCO_DEPOIS`: `(linha dentro do bloco, a partir de 1; "trecho")`, o alvo do zoom.
- `RODAR = "python busca.py"`: vira `... antes` / `... depois`.
- `OPCOES`, `CORRETA` e `LICAO` (texto curto do console; opcional).
- `ABERTURA` (4 falas) e `RESOLUCAO`: `antes` (2), `depois` (2), `placar` (1) e `licao` (1).
- `MEDICAO`: **gerada pelo `--medir`. Não escreva à mão.**

## 4. Narração (~150 palavras; mire em 68 a 69 s no `--extras`)
- **Gancho** sem o número: "Mudei uma linha... e esse código ficou absurdamente mais rápido."
- **PAUSA:** "Pausa... chuta... e comenta: A, B, C ou D?"
- **`antes`, fala 2:** precisa durar o tempo de digitar o comando + o tempo da versão lenta + ~0,3 s (cerca de 12 a 16 palavras). Ela termina no tempo ("... e para em quase três segundos.").
- **`depois`, fala 2:** termina no tempo ("... um vírgula quatro milésimo de segundo.").
- **`placar`:** "Dividindo um tempo pelo outro... quase duas mil vezes mais rápido... Letra D. Passou!"
- **`licao`:** a regra prática em 1 frase.

## 5. Legendas e layout
- A grade tem ~40 colunas, então o LOG aceita **~30 caracteres por linha** (2 linhas). O motor dá erro se passar.
- **Capa:** as 2 versões e as 4 faixas, com `> COMENTA A LETRA`.
- **Post:** "Quantas vezes mais rápido? Chuta nos comentários... (tempos medidos de verdade)".

A narração segue a `crt-narracao`. Os resultados se chamam `antes`, `depois` (onde o cronômetro para) e `placar`.
