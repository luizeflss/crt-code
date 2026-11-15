# -*- coding: utf-8 -*-
# Conteúdo do vídeo: BUG #01, running sum (fonte: LeetCode 1480).
# O culpado é o range (linha 2); a linha "suspeita" out[i - 1] é inocente.
# Renderize com: python engine/gerar_video_crt.py conteudos/bug-running-sum.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="bug-running-sum",
    formato="bug_hunt",
    serie="BUG",
    numero=1,
    titulo="O ÍNDICE MENOS UM",
    dificuldade="FÁCIL",
    fonte="LeetCode 1480 - Running Sum of 1d Array",
)

EXEMPLO = "running_sum.py  [1,2,3] -> [1, 3, 6]"

# O código na tela: a assinatura (vira a linha de status) e o corpo, com as linhas
# numeradas a partir de 1 na margem. O espectador comenta o número da linha.
DEF = "def running_sum(nums):"
CODIGO = [
    "out = nums[:]",
    "for i in range(len(out)):",
    "    out[i] += out[i - 1]",
    "return out",
]

# 1) o teste que falha
TESTE = dict(cmd="running_sum([1, 2, 3])",
             res="-> [4, 6, 9]  ESPERADO [1, 3, 6]")
# 2) suspeitos inocentados, na ordem em que a câmera visita: (linha, trecho)
SUSPEITAS = [(3, "out[i - 1]"), (1, "nums[:]")]
# 3) o bug (linha, trecho), o trace que mostra o erro e a linha corrigida
#    ("out: [" ocupa 6 colunas, então o 1º elemento está na coluna 6)
BUG = dict(linha=2, trecho="range(len(out))",
           correcao="for i in range(1, len(out)):",
           cmd="passo_a_passo([1, 2, 3])",
           trace=[("out: [1, 2, 3]", "      ^  i=0: out[0] += out[-1]"),
                  ("out[-1] é o ÚLTIMO: 3", "out[0] = 1 + 3 = 4"),
                  ("out: [4, 2, 3]", "      ^  o erro se espalha: [4, 6, 9]")])
# 4) depois da correção, os testes rolando
TESTES_OK = dict(cmd="rodar_testes(running_sum)",
                 trace=[("[1,2,3]     -> [1, 3, 6]     OK", ""),
                        ("[1,2,3]     -> [1, 3, 6]     OK", "[5]         -> [5]           OK"),
                        ("[5]         -> [5]           OK", "[]          -> []            OK"),
                        ("[]          -> []            OK", "[-1,2,-3]   -> [-1, 1, -2]   OK"),
                        ("[-1,2,-3]   -> [-1, 1, -2]   OK", "[0,4,0]     -> [0, 4, 4]     OK")],
                 res="-> 5/5 OK  ::  O(n)")

# Falas: (legenda do LOG, texto falado). A 1ª é o gancho; a legenda com PAUSA
# dispara a contagem regressiva e pede o comentário com o número da linha.
ABERTURA = [
    ("1 BUG ESCONDIDO EM 4 LINHAS. VOCÊ ACHA?",
     "Esse código tem um bug escondido em quatro linhas. Você acha?"),
    ("RUNNING SUM: CADA POSIÇÃO VIRA A SOMA ATÉ ELA.",
     "Running sum: cada posição vira a soma de todos os números até ela."),
    ("[1,2,3] TEM QUE VIRAR [1, 3, 6].",
     "Um, dois, três tem que virar um, três, seis."),
    ("ONDE ESTÁ O BUG? PAUSA E COMENTA A LINHA.",
     "Onde está o bug? Pausa... e comenta o número da linha."),
]
# teste: 1 fala (termina no resultado) | s1, s2: 1 fala cada | bug: 2 (o trecho; o trace)
# fix: 2 (a correção, enquanto a linha é redigitada; os testes, terminando em "Passou!")
RESOLUCAO = {
    "teste": [("RODANDO [1,2,3]... SAI [4, 6, 9].",
               "Rodando o teste com um, dois, três... a saída é quatro, seis, nove.")],
    "s1": [("SUSPEITO 1: LINHA 3, OUT[I-1]. SOMA O ANTERIOR... CERTO.",
            "Primeiro suspeito: a linha três, out de i menos um. Soma o anterior... parece certo.")],
    "s2": [("LINHA 1: NUMS[:] COPIA A LISTA. CERTO TAMBÉM.",
            "A linha um copia a lista com nums dois pontos, pra não estragar a original. Certo também.")],
    "bug": [("O BUG ESTÁ NA LINHA 2: O RANGE COMEÇA EM 0.",
             "O bug está na linha dois: o range começa em zero."),
            ("COM I = 0, OUT[-1] É O ÚLTIMO: 1 + 3 = 4.",
             "Com i igual a zero, out de menos um é o último elemento... e o primeiro vira quatro.")],
    "fix": [("CORREÇÃO: O RANGE COMEÇA EM 1.",
             "A correção é pequena: o range começa em um, e o primeiro número fica como está."),
            ("TESTES DE NOVO: UMA PASSADA, O(N). PASSOU!",
             "Rodando os testes de novo: uma passada só, O de N... Passou!")],
}
# o resultado do teste tem 3 palavras ("quatro, seis, nove"): o FALHOU cai na 1ª
RES_PALAVRAS = {"teste": 3}

# ---- teste de verdade (--testar) -----------------------------------------


def referencia(nums):
    out, s = [], 0
    for x in nums:
        s += x
        out.append(s)
    return out


def gerar_caso(rng):
    return ([rng.randint(-5, 9) for _ in range(rng.randint(0, 8))],)


CASOS_FIXOS = [([1, 2, 3],), ([5],), ([],), ([-1, 2, -3],), ([0, 4, 0],), ([1, 1, 1, 1],)]

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/bug-running-sum.wav
TEMPOS = [
    (0.300, 3.720),
    (4.440, 8.170),
    (8.875, 11.445),
    (12.105, 15.315),
    (17.905, 21.765),
    (22.965, 28.475),
    (29.675, 34.795),
    (35.995, 39.055),
    (39.535, 44.525),
    (45.725, 49.845),
    (50.445, 54.535),
]
NARRACAO = [
    (0.210, 3.630, 0.300),
    (4.110, 7.840, 4.440),
    (8.310, 10.880, 8.875),
    (11.320, 14.530, 12.105),
    (15.490, 19.350, 17.905),
    (20.230, 25.740, 22.965),
    (26.410, 31.530, 29.675),
    (32.300, 35.360, 35.995),
    (35.680, 40.670, 39.535),
    (41.180, 45.300, 45.725),
    (45.780, 49.870, 50.445),
]
RES_T = {"teste": 20.870, "fix": 54.155}
# <<< NARRAÇÃO
