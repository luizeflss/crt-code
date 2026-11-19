# -*- coding: utf-8 -*-
# Conteúdo do vídeo: BUG #03, inverter "no lugar" x religar o nome (fonte: LeetCode 832).
# A ideia da pauta (s = s[::-1] religa o nome local; quem chamou não vê) aplicada à
# variável do for: `row = row[::-1]` cria uma lista NOVA, o for troca os pixels dela,
# e a imagem original volta igual. Correção: row.reverse() (vira a própria lista).
# O culpado é a linha 2; as linhas "estranhas" (1 - row[j] e o range) são inocentes.
# Nome curto (row) de propósito: com linhas de até 29 caracteres, o zoom dos suspeitos
# mostra a linha inteira com a margem (?? -> ok); com "fileira", o começo era cortado.
# Renderize com: python engine/gerar_video_crt.py conteudos/bug-reverse-string.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="bug-reverse-string",
    formato="bug_hunt",
    serie="BUG",
    numero=3,
    titulo="INVERTEU... SÓ QUE NÃO",
    dificuldade="FÁCIL",
    fonte="LeetCode 832 - Flipping an Image",
)

EXEMPLO = "imagem.py  [[1,1,0]] -> [[1,0,0]]"

DEF = "def vira_imagem(img):"
CODIGO = [
    "for row in img:",
    "    row = row[::-1]",
    "    for j in range(len(row)):",
    "        row[j] = 1 - row[j]",
    "return img",
]

# 1) o teste que falha: a imagem volta igualzinha
TESTE = dict(cmd="vira_imagem([[1, 1, 0]])",
             res="-> [[1, 1, 0]]  ESPERADO [[1, 0, 0]]")
# 2) suspeitos inocentados, na ordem em que a câmera visita: (linha, trecho)
SUSPEITAS = [(4, "1 - row[j]"), (3, "range(len(row))")]
# 3) o bug, o trace e a linha corrigida
BUG = dict(linha=2, trecho="row = row[::-1]",
           correcao="    row.reverse()",
           cmd="passo_a_passo([[1, 1, 0]])",
           trace=[("img[0]: [1, 1, 0]", "row:    [0, 1, 1]  <- lista NOVA"),
                  ("img[0]: [1, 1, 0]", "row:    [1, 0, 0]  <- só a nova"),
                  ("a lista nova some no fim da volta", "return img -> [[1, 1, 0]]")])
# 4) depois da correção, os testes rolando
TESTES_OK = dict(cmd="rodar_testes(vira_imagem)",
                 trace=[("[[1,1,0]]      -> [[1,0,0]]  OK", ""),
                        ("[[1,1,0]]      -> [[1,0,0]]  OK", "[[0]]          -> [[1]]      OK"),
                        ("[[0]]          -> [[1]]      OK", "[[1,0,1]]      -> [[0,1,0]]  OK"),
                        ("[[1,0,1]]      -> [[0,1,0]]  OK", "[[0,0],[1,1]]  -> [[1,1],[0,0]]  OK"),
                        ("[[0,0],[1,1]]  -> [[1,1],[0,0]]  OK", "[[1,0,0,1]]    -> [[0,1,1,0]]  OK")],
                 res="-> 5/5 OK  ::  O(n)")

ABERTURA = [
    ("ESSA FUNÇÃO VIRA A IMAGEM... E NADA MUDA.",
     "Essa função vira a imagem... e nada muda."),
    ("ESPELHA CADA FILEIRA E TROCA 0 POR 1.",
     "Ela espelha cada fileira de pixels... e troca zero por um."),
    ("[[1,1,0]] TEM QUE VIRAR [[1,0,0]].",
     "Um, um, zero, espelhado e trocado, tem que virar um, zero, zero."),
    ("ONDE ESTÁ O BUG? PAUSA E COMENTA A LINHA.",
     "Onde está o bug? Pausa... e comenta o número da linha."),
]
RESOLUCAO = {
    "teste": [("RODANDO [[1,1,0]]... SAI [[1,1,0]].",
               "Rodando o teste com um, um, zero... e a saída continua um, um, zero.")],
    "s1": [("SUSPEITO 1: LINHA 4, 1 - ROW[J]. SÓ TROCA 0 E 1.",
            "Primeiro suspeito: a linha quatro, um menos o pixel. Parece estranho... mas só troca zero por um. Certo.")],
    "s2": [("SUSPEITO 2: LINHA 3, O RANGE PASSA EM CADA PIXEL. CERTO.",
            "Segundo suspeito: a linha três, com range, passa por cada posição da fileira. Certo também.")],
    "bug": [("O BUG ESTÁ NA LINHA 2: [::-1] CRIA UMA CÓPIA.",
             "O bug está na linha dois: o fatiamento cria uma cópia virada... e o nome row passa a apontar pra ela."),
            ("O FOR TROCA OS PIXELS DA CÓPIA. A IMG NEM VÊ.",
             "O for troca os pixels da cópia... e a imagem original nunca fica sabendo.")],
    "fix": [("CORREÇÃO: ROW.REVERSE() VIRA A PRÓPRIA LISTA.",
             "A correção: row ponto reverse... vira a própria lista, sem criar outra."),
            ("TESTES DE NOVO: A IMAGEM VIRA. PASSOU!",
             "Rodando os testes de novo: agora a imagem vira de verdade... Passou!")],
}
# o resultado do teste tem 3 palavras ("um, um, zero"): o FALHOU cai na 1ª
RES_PALAVRAS = {"teste": 3}

POST_TAGS = ["#listas", "#inplace", "#leetcode832"]

# ---- teste de verdade (--testar) -----------------------------------------


def referencia(img):
    return [[1 - x for x in reversed(f)] for f in img]


def gerar_caso(rng):
    linhas, colunas = rng.randint(1, 4), rng.randint(1, 5)
    return ([[rng.randint(0, 1) for _ in range(colunas)] for _ in range(linhas)],)


CASOS_FIXOS = [([[1, 1, 0]],), ([[0]],), ([[1, 0, 1]],), ([[0, 0], [1, 1]],), ([[1, 0, 0, 1]],),
               ([[1, 1, 0], [1, 0, 1], [0, 0, 0]],), ([],)]
