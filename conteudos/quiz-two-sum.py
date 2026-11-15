# -*- coding: utf-8 -*-
# Conteúdo do vídeo: QUIZ #01, Two Sum (fonte: LeetCode 1). Correta: A.
# Renderize com: python engine/gerar_video_crt.py conteudos/quiz-two-sum.py [--testar|--extras|--stills|--checar]

META = dict(
    id="quiz-two-sum",
    formato="quiz",
    serie="QUIZ",
    numero=1,
    titulo="QUAL ACHA O PAR CERTO?",
    dificuldade="FÁCIL",
    fonte="LeetCode 1 - Two Sum",
)

# Linha 3 do cabeçalho: arquivo + o exemplo que derruba a opção C
EXEMPLO = "two_sum.py  [2,7,11,15], 9 -> [0, 1]"

# 4 opções quase iguais (corpo de `def opcao_x(nums, target):`).
#   mark  = linhas com ">" e brilho quando a opção está em foco
#   focus = [(linha, trecho)] alvos da câmera (na correta, as 2 linhas-chave em ordem)
#   trace = quadros (linha1, linha2) da execução; "^" alinhado à coluna do elemento atual
#           ("nums: [" ocupa 7 colunas, então o 1º elemento está na coluna 7)
OPTIONS = {
    "A": dict(  # CORRETA: procura o complemento ANTES de guardar o número
        code=["seen = {}",
              "for i, x in enumerate(nums):",
              "    if target - x in seen:",
              "        return [seen[target - x], i]",
              "    seen[x] = i"],
        ok=True, mark=[2, 4],
        focus=[(2, "target - x in seen"), (4, "seen[x] = i")],
        trace=[("[2,7,11,15], 9 -> [0, 1]  OK", ""),
               ("[2,7,11,15], 9 -> [0, 1]  OK", "[3,2,4], 6     -> [1, 2]  OK"),
               ("[3,2,4], 6     -> [1, 2]  OK", "[3,3], 6       -> [0, 1]  OK"),
               ("[3,3], 6       -> [0, 1]  OK", "[1,5,0], 5     -> [1, 2]  OK"),
               ("[1,5,0], 5     -> [1, 2]  OK", "[-1,-2,-3], -5 -> [1, 2]  OK")],
        cmd="rodar_testes(opcao_a)",
        res="-> 5/5 OK  ::  O(n)"),
    "B": dict(  # falha: guarda antes de procurar, o número acha ele mesmo
        code=["seen = {}",
              "for i, x in enumerate(nums):",
              "    seen[x] = i",
              "    if target - x in seen:",
              "        return [seen[target - x], i]"],
        ok=False, mark=[2],
        focus=[(2, "seen[x] = i")],
        trace=[("nums: [3, 2, 4]", "       ^  i=0  seen = {3: 0}"),
               ("nums: [3, 2, 4]", "       ^  6 - 3 = 3 in seen!")],
        cmd="opcao_b([3, 2, 4], 6)",
        res="-> [0, 0]      ESPERADO [1, 2]"),
    "C": dict(  # falha: seen.get() devolve o índice 0, que é falsy
        code=["seen = {}",
              "for i, x in enumerate(nums):",
              "    if seen.get(target - x):",
              "        return [seen[target - x], i]",
              "    seen[x] = i"],
        ok=False, mark=[2],
        focus=[(2, "seen.get(target - x)")],
        trace=[("nums: [2, 7, 11, 15]", "       ^  seen = {2: 0}"),
               ("nums: [2, 7, 11, 15]", "          ^  seen.get(2) -> 0"),
               ("if 0: falso, pula o par", "fim do for -> None")],
        cmd="opcao_c([2, 7, 11, 15], 9)",
        res="-> None        ESPERADO [0, 1]"),
    "D": dict(  # falha: `seen[x] = i` recuado para dentro do if, depois do return
        code=["seen = {}",
              "for i, x in enumerate(nums):",
              "    if target - x in seen:",
              "        return [seen[target - x], i]",
              "        seen[x] = i"],
        ok=False, mark=[4],
        focus=[(4, "        seen[x] = i")],
        trace=[("nums: [3, 3]", "       ^  3 in seen?  seen = {}"),
               ("seen[x] = i nunca roda", "(fica depois do return)"),
               ("nums: [3, 3]", "          ^  3 in seen?  seen = {}")],
        cmd="opcao_d([3, 3], 6)",
        res="-> None        ESPERADO [0, 1]"),
}

# Resolução: 3 incorretas primeiro, a correta por último.
ORDEM = ["C", "B", "D", "A"]

# Falas: (legenda do LOG, texto falado). A 1ª é o gancho (segundo 0).
# A legenda com PAUSA dispara a contagem regressiva e pede o comentário.
ABERTURA = [
    ("3 DESTES TWO SUMS MENTEM PRA VOCÊ.",
     "Três destes Two Sums mentem pra você."),
    ("ACHE 2 NÚMEROS QUE SOMAM O ALVO E DEVOLVA OS ÍNDICES.",
     "O desafio: achar dois números que somam o alvo... e devolver os índices."),
    ("[2,7,11,15], ALVO 9: 2 + 7. ÍNDICES 0 E 1.",
     "Dois, sete, onze, quinze, alvo nove: dois mais sete. Índices zero e um."),
    ("SÓ 1 DESSAS 4 FUNCIONA. PAUSA, ESCOLHE E COMENTA: A, B, C OU D?",
     "Só uma dessas quatro funciona. Pausa... escolhe... e comenta: A, B, C ou D?"),
]
# 2 falas por opção: 1ª = o bug (câmera no trecho); 2ª = o teste (termina no resultado).
RESOLUCAO = {
    "C": [("OPÇÃO C USA SEEN.GET... MAS O ÍNDICE 0 É FALSY.",
           "Opção C usa seen ponto get... mas o índice zero é falsy."),
          ("EM [2,7,11,15], O 2 ESTÁ NO ÍNDICE 0: NONE.",
           "Em dois, sete, onze, quinze, o dois está no índice zero... e ela devolve None.")],
    "B": [("OPÇÃO B GUARDA O NÚMERO ANTES DE PROCURAR O PAR.",
           "Opção B guarda o número antes de procurar o complemento."),
          ("EM [3,2,4], ALVO 6, O 3 ACHA ELE MESMO: [0, 0].",
           "Em três, dois, quatro, com alvo seis, o três encontra ele mesmo: zero, zero.")],
    "D": [("OPÇÃO D: UM RECUO A MAIS. O SEEN FICOU DEPOIS DO RETURN.",
           "Opção D tem um recuo a mais: o seen ficou depois do return."),
          ("O DICIONÁRIO NUNCA ENCHE. EM [3,3]: NONE.",
           "O dicionário nunca enche... e em três, três, ela devolve None.")],
    "A": [("SOBROU A A. PROCURA O PAR PRIMEIRO... E SÓ DEPOIS GUARDA.",
           "Sobrou a A. Primeiro procura o complemento... e só depois guarda o número."),
          ("UMA PASSADA SÓ, COM DICIONÁRIO: O(N). PASSOU!",
           "Uma passada só, com dicionário: O de N. Passou!")],
}

# Resultado com mais de 1 palavra: o FALHOU cai no começo dele ("zero, zero").
RES_PALAVRAS = {"B": 2}

# ---- teste de verdade (--testar) -----------------------------------------
ASSINATURA = "nums, target"


def referencia(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return None


def gerar_caso(rng):
    # como no LeetCode: exatamente uma solução
    while True:
        n = rng.randint(2, 8)
        nums = [rng.randint(-6, 12) for _ in range(n)]
        i, j = sorted(rng.sample(range(n), 2))
        target = nums[i] + nums[j]
        pares = [(a, b) for a in range(n) for b in range(a + 1, n) if nums[a] + nums[b] == target]
        if len(pares) == 1:
            return (nums, target)


def confere(saida, caso):
    return isinstance(saida, list) and sorted(saida) == referencia(*caso)


CASOS_FIXOS = [([2, 7, 11, 15], 9), ([3, 2, 4], 6), ([3, 3], 6), ([1, 5, 0], 5), ([-1, -2, -3], -5)]

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/quiz-two-sum.wav
TEMPOS = [
    (0.300, 2.830),
    (3.210, 7.780),
    (8.220, 14.900),
    (15.700, 21.910),
    (22.660, 26.620),
    (27.180, 32.490),
    (33.090, 36.180),
    (36.530, 41.570),
    (42.170, 46.080),
    (46.450, 50.120),
    (50.720, 55.200),
    (55.530, 59.370),
]
NARRACAO = [
    (0.160, 2.690, 0.300),
    (3.070, 7.640, 3.210),
    (8.080, 14.760, 8.220),
    (15.560, 21.770, 15.700),
    (22.970, 26.930, 22.660),
    (27.490, 32.800, 27.180),
    (33.730, 36.820, 33.090),
    (37.170, 42.210, 36.530),
    (43.090, 47.000, 42.170),
    (47.370, 51.040, 46.450),
    (51.700, 56.180, 50.720),
    (56.510, 60.350, 55.530),
]
RES_T = {"C": 32.120, "B": 40.908, "D": 49.770, "A": 59.060}
# <<< NARRAÇÃO
