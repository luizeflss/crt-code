---
name: crt-pauta
description: Lê e atualiza a pauta de vídeos do crt_code (pauta.json). Escolhe o próximo desafio de um formato, reserva o número da série e a letra correta, e marca como produzido ou postado. Use quando o usuário pedir o próximo vídeo, perguntar o que falta, avisar que postou, ou quando for preciso acrescentar desafios à pauta.
---

# crt-pauta: a pauta (`pauta.json`)

Sempre altere a pauta com `engine/pauta.py`. Ele mantém o layout do arquivo e garante as regras. Não edite o JSON à mão, exceto para **acrescentar** desafios novos.

`PY` = `.\.venv\Scripts\python.exe`

| Ação | Comando |
|---|---|
| Resumo | `PY engine\pauta.py status` |
| Próximo(s) de um formato | `PY engine\pauta.py proximo quiz -n 3` (formatos: `quiz`, `bug_hunt`, `saida_misteriosa`, `antes_depois`) |
| Começar a produzir | `PY engine\pauta.py iniciar <id> [--letra B]` |
| Vídeo sem voz pronto | `PY engine\pauta.py produzido <id>` |
| Usuário postou | `PY engine\pauta.py postado <id> [--data AAAA-MM-DD]` |
| Ver um item | `PY engine\pauta.py mostrar <id>` |

## Regras
- **Status:** `pendente` → `em_producao` (com `iniciar`) → `produzido` → `postado`.
- **"Faz o próximo quiz"** = o primeiro `pendente` daquele formato, na ordem da lista. Para um lote, use `proximo <formato> -n 3`.
- **Número da série:**
  - `iniciar` atribui `meta.series[formato].proximo_numero` e incrementa. Esse número vai em `META["numero"]` do conteúdo.
  - Rode `iniciar` **antes** de escrever o conteúdo.
  - Num lote, rode `iniciar` para cada vídeo, um depois do outro.
- **Letra correta** (quiz e saída misteriosa):
  - nunca igual a uma das 2 últimas de `meta.letras_corretas_usadas`;
  - o `iniciar` sugere a menos usada recentemente e recusa letra proibida.
- **Commit:** a cada mudança de status, faça commit da pauta, junto com o conteúdo quando houver, e push.
  - No PowerShell 5.1, escreva a mensagem num arquivo e use `git commit -F`.
- Se o usuário disser qual vídeo postou sem dar o id, procure pelo título ou pela série/número (`mostrar` ou `status`).

## Acrescentar desafios
Mantenha os campos dos itens existentes:
- `id` = `<formato curto>-<slug>`: `quiz-`, `bug-`, `saida-`, `turbo-`;
- `formato`, `tema_serie` (`"erros_de_iniciante"` ou `null`);
- `titulo` (MAIÚSCULAS, sem número, ≤ ~30 caracteres, sem "LeetCode");
- `gancho`, `fonte` (`{ "tipo": "leetcode", "numero": N, "nome": "..." }` ou `{ "tipo": "python", "nome": "..." }`);
- `dificuldade` (`facil` | `medio`);
- `ideia`: a pegadinha, com o input que a derruba e a saída. **Confira a saída rodando de verdade no Python 3.15.**

Finalize com `letra_correta: null, numero: null, status: "pendente", produzido_em: null, postado_em: null`. Insira o item no bloco do formato dele e depois rode `PY engine\pauta.py status` para validar.
