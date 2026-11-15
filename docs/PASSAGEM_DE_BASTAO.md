# crt_code — passagem de bastão (14/11/2026)

> Cole este arquivo no início da sessão nova, junto com o kit: `model.md`, `STYLE.md`, `gerar_video_crt.py`, `VT323-Regular.ttf`.
> Tudo o que está aqui substitui decisões antigas da conversa anterior.

## 1. O canal
- **Perfil:** `crt_code` no TikTok, um canal "dark" (sem rosto) com desafios de Python.
- **Estética:** terminal CRT P3 âmbar, definida no `STYLE.md`.
- **Meta:** **10 a 15 vídeos por semana** (cerca de 2 por dia), com objetivo de **monetizar** pelo Creator Rewards Program.
- **Requisitos de monetização:** vídeo **com mais de 1 min**, original, a partir de 10 mil seguidores e 100 mil views em 30 dias, conta pessoal.

## 2. Decisões em vigor
| Tema | Decisão |
|---|---|
| Duração | **65 a 70 s** em todos os formatos. Os 60,0 s antigos **não** monetizam |
| Narração | **Google AI Studio**, voz **Aoede** (feminina, pt-BR). A ElevenLabs foi **descartada** |
| Arquivo de voz | o usuário baixa o **WAV direto do AI Studio**, sem gravar a tela, e anexa na sessão |
| Capa | **gerada automaticamente pelo script**, no estilo CRT (1080x1920). O Nano Banana deixa de ser usado |
| Gancho | frase de gancho **já no segundo 0**. O CRT ligando fica em ~0,3 s |
| Título | **sem "LeetCode"** na tela. O título fala do bug ou do tema, com série numerada (ex.: `BUG #07`). O LeetCode é só fonte |
| Comentário | a narração pede "comenta A, B, C ou D" antes da revelação |
| Legenda do post | gerada junto com o vídeo (`post.txt`), com SEO: "python iniciante", "erro comum python", "entrevista de programação" |
| Ferramenta | **Claude Code**, rodando **localmente no PC do usuário** (Windows, Ryzen 7 5700G), dentro do clone do repositório |
| Repositório | **GitHub (privado)** com motor, fonte, pauta, `CLAUDE.md` e skills. Commit e push a cada etapa concluída |
| Pauta | **arquivo no mesmo repositório** (ex.: `pauta.json`) com status: pendente, produzido, postado |
| Sessões | **um lote de 2 a 3 vídeos por sessão**. Entre lotes, `/clear` ou uma sessão nova. Pedir 1 folha de frames de conferência por vídeo, no máximo |

## 3. Formatos (todos com a mesma estética e 65 a 70 s)
1. **Quiz:** o formato atual, com 4 opções, 3 incorretas e 1 correta, testadas de verdade.
2. **Bug hunt:** 1 código e a pergunta "onde está o bug?". Para passar de 1 min, usar **2 rodadas** ou uma explicação maior (decidir ao construir). A câmera "suspeita" de 2 ou 3 linhas, faz zoom no bug, a linha corrigida é redigitada e vira PASSOU.
3. **Saída misteriosa:** "o que este código imprime?", com 4 saídas como opções. O trace variável por variável é o destaque, e o console imprime a saída real no final.
4. **Antes e depois:** a versão lenta contra a rápida, com um cronômetro no console usando **tempos medidos de verdade**.

"Erros de iniciante" é um **tema de série**, não um formato. Entra em qualquer um dos quatro.

## 4. Estrutura planejada
### Repositório no GitHub (ex.: `crt_code`), clonado no PC
```
CLAUDE.md                   # contexto do projeto (gerado a partir deste documento); lido em toda sessão
.claude/skills/<nome>/SKILL.md   # as 7 skills, versionadas no repositório
engine/gerar_video_crt.py   # motor (hoje: v3 + correções do LC242)
engine/VT323-Regular.ttf
pauta.json                  # banco de desafios + status
docs/STYLE.md, docs/model.md, docs/PASSAGEM_DE_BASTAO.md   # referência
entrada/                    # o usuário coloca aqui os WAVs do AI Studio  (fora do git)
saida/<id>/                 # vídeo, capa, post.txt, roteiro de cada vídeo   (fora do git)
requirements.txt            # numpy, pillow, scipy, imageio[ffmpeg]
.gitignore                  # entrada/, saida/, *.mp4, *.wav
```
### Skills (7) em `.claude/skills/` dentro do repositório
| Skill | Conteúdo |
|---|---|
| `crt-nucleo` | Prompt Mestre + STYLE juntos: safe zones, layout automático, efeitos (zoom, trace, glitch, tremida, varredura, pulso), som, final com o ícone, capa, `post.txt`, checagens, 65 a 70 s, gancho, título sem LeetCode, pedido de comentário, pastas `entrada/` e `saida/` |
| `crt-quiz` | estrutura, roteiro e campos do formato quiz |
| `crt-bug-hunt` | idem para o bug hunt |
| `crt-saida-misteriosa` | idem para a saída misteriosa |
| `crt-antes-depois` | idem para o antes e depois |
| `crt-narracao` | encaixe do WAV (ver seção 6) |
| `crt-pauta` | ler e escrever o `pauta.json`, escolher o "próximo", variar a letra correta e a dificuldade |

## 5. Ordem de construção
0. Instalar as dependências Python (`requirements.txt`) e fazer **1 render de teste** do motor atual no PC, por exemplo com `--stills 20,59`, para confirmar que tudo roda no Windows. O `multiprocessing` já está protegido pelo `if __name__ == "__main__"`.
1. Criar a estrutura do repositório (seção 4), gerar o `CLAUDE.md` a partir deste documento e escrever o `pauta.json` inicial com 30 a 50 desafios, misturando os formatos. Commit e push.
2. Motor: duração de 65 a 70 s, gancho no início, título por série, capa automática e `post.txt`. **Testar com 1 quiz.**
3. Skills `crt-nucleo`, `crt-quiz`, `crt-narracao` e `crt-pauta`.
4. Bug hunt: motor + skill + 1 vídeo de teste. Depois a saída misteriosa, e depois o antes e depois, **um formato por vez**.

## 6. Lições aprendidas (não repetir erros)
- **Narração:**
  - O TTS lê em ~45 s um texto "de 52 s". Escrever ~140 a 150 palavras para cada 50 s de fala e **recalcular para 65 a 70 s**.
  - **Cada opção tem 2 frases**: a 1ª é o bug, durante o zoom; a 2ª é o teste, durante a execução, terminando na palavra do resultado.
- **Encaixe da voz:**
  - Detectar as frases pela energia (janelas de 10 ms, limiar de −32 a −38 dB).
  - Descartar o silêncio do começo e do fim.
  - **Calcular as janelas dos blocos pela fala real**, mudando RESOLVE e SCENE3_T.
  - Se faltar tempo, encurtar as pausas; em último caso, acelerar até 1,10x com `atempo`.
  - FALHOU e PASSOU caem na palavra do resultado.
- **Safe zone:** 0 pixels fora de X 50–910 × Y 220–1590, **incluindo a transformação final**. Atenção a acentos no topo e a letras "afundando" perto do LOG.
- **Legendas do LOG:** no máximo 2 linhas, cada uma com `colunas − 10` caracteres. O script dá erro se passar.
- **Câmera:** abre o enquadramento para mostrar a linha desde o começo quando possível (`z_fit`). Durante o movimento, o afterglow fica curto (τ 0,022).
- **Quiz:** testar as 4 opções contra uma referência em milhares de entradas. Cada incorreta precisa falhar **exatamente** no input mostrado. Variar a letra correta entre vídeos (já usadas: B, C, A, D, C).
- **Ambiente:** o render leva ~5 min por vídeo com 2 processos na nuvem. No PC, use `--workers` igual ao número de núcleos físicos (8 no 5700G).

## 7. Preparação feita pelo usuário (antes da 1ª sessão no Claude Code)
1. Instalar o Git for Windows, o Python 3.12 (com "Add to PATH" marcado) e o Claude Code (`irm https://claude.ai/install.ps1 | iex` no PowerShell).
2. Criar o repositório **privado** `crt_code` no GitHub, cloná-lo no PC e copiar para dentro dele os 5 arquivos do kit.
3. Abrir o PowerShell na pasta, rodar `claude`, entrar com a conta Pro e mandar a mensagem de abertura (seção 9).

## 8. Fluxo final esperado (depois de tudo pronto)
1. Usuário: "faz o próximo quiz" (ou bug hunt, saída misteriosa, antes e depois).
2. Claude: roteiro do AI Studio + vídeo sem voz + capa + `post.txt` em `saida/<id>/`; a pauta é marcada como "produzido".
3. Usuário: gera a voz no AI Studio (Aoede), salva o WAV em `entrada/` e avisa.
4. Claude: vídeo final com narração em `saida/<id>/`.
5. Usuário: agenda no TikTok Studio e avisa; a pauta é marcada como "postado" (commit).

## 9. Mensagem de abertura da 1ª sessão no Claude Code
> Leia o PASSAGEM_DE_BASTAO.md e os arquivos do kit nesta pasta (model.md, STYLE.md, gerar_video_crt.py, VT323-Regular.ttf). Ele substitui qualquer decisão antiga. Siga a ordem de construção da seção 5, começando pelo passo 0. Faça commit e push ao fim de cada passo e me mostre o resultado antes de seguir para o próximo.
