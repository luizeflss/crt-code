# -*- coding: utf-8 -*-
# Conteúdo do vídeo: SAÍDA #01, a grade clonada ([[0] * 3] * 3). Correta: B.
# Renderize com: python engine/gerar_video_crt.py conteudos/saida-grade-copiada.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="saida-grade-copiada",
    formato="saida_misteriosa",
    serie="SAÍDA",
    numero=1,
    titulo="A GRADE CLONADA",
    dificuldade="FÁCIL",
    fonte="python: [[0]*3]*3",
)

EXEMPLO = "grade.py  o que sai no print(g)?"

# O programa inteiro (nível de módulo). O ponteiro de execução "> " anda pelas linhas.
CODIGO = [
    "g = [[0] * 3] * 3",
    "g[0][0] = 1",
    "print(g)",
]

# As 4 saídas possíveis; o --testar roda o programa e confere que só a CORRETA bate.
OPCOES = {
    "A": "[[1, 0, 0], [0, 0, 0], [0, 0, 0]]",
    "B": "[[1, 0, 0], [1, 0, 0], [1, 0, 0]]",
    "C": "[[1, 1, 1], [0, 0, 0], [0, 0, 0]]",
    "D": "[[1, 1, 1], [1, 1, 1], [1, 1, 1]]",
}
CORRETA = "B"

# Trace: cada passo = zoom na linha + 2 linhas de variáveis no console.
# Até ~28 caracteres por linha de variável: o zoom se ajusta para mostrá-las inteiras.
PASSOS = [
    dict(linha=1, trecho="[[0] * 3] * 3",
         vars=("g = [L, L, L]  L = [0, 0, 0]", "g[0] is g[2] -> True")),
    dict(linha=2, trecho="g[0][0] = 1",
         vars=("L[0] = 1   (L = g[0] = g[2])", "g[1][0] -> 1   g[2][0] -> 1")),
    dict(linha=3, trecho="print(g)",
         vars=("print mostra a MESMA L", "3 vezes: [L, L, L]")),
]
# Ordem em que as erradas são riscadas (acompanha a fala da eliminação)
ELIMINA = ["D", "C", "A"]
RODAR = dict(cmd="python grade.py")
# Lição: a linha corrigida e o que o programa passa a imprimir
LICAO = dict(linha=1, correcao="g = [[0] * 3 for _ in range(3)]",
             saida="[[1, 0, 0], [0, 0, 0], [0, 0, 0]]")

# Falas: (legenda do LOG, texto falado). A 1ª é o gancho; a legenda com PAUSA
# dispara a contagem regressiva e pede o comentário.
ABERTURA = [
    ("3 LINHAS DE PYTHON. QUASE TODO MUNDO ERRA A SAÍDA.",
     "Três linhas de Python... e quase todo mundo erra a saída."),
    ("UMA GRADE 3X3 DE ZEROS. MUDO SÓ O CANTO DE CIMA.",
     "Uma grade três por três, cheia de zeros. Eu mudo só o canto de cima... e imprimo."),
    ("QUAL DAS 4 SAÍDAS APARECE NO PRINT?",
     "Qual dessas quatro saídas aparece na tela?"),
    ("PAUSA, ESCOLHE E COMENTA: A, B, C OU D?",
     "Pausa... escolhe... e comenta: A, B, C ou D?"),
]
RESOLUCAO = {
    "passo1": [("VEZES 3 NÃO CRIA 3 LISTAS: SÃO 3 NOMES PRA MESMA.",
                "Passo a passo. Vezes três, numa lista de listas, não cria três listas... cria três referências pra mesma lista.")],
    "passo2": [("G[0][0] = 1 MUDA A LISTA ÚNICA. AS 3 LINHAS MUDAM.",
                "Então, g zero zero igual a um muda essa lista única... e as três linhas mudam juntas.")],
    "passo3": [("O PRINT MOSTRA A MESMA LISTA 3 VEZES.",
                "E o print só mostra a mesma lista, três vezes seguidas, uma em cada linha.")],
    "elimina": [("D E C MUDAM A LINHA. A É O QUE TODO MUNDO ESPERA.",
                 "D e C mudariam a linha inteira. E a A é o que todo mundo espera... mas não é o que o Python faz.")],
    "revela": [("RODANDO DE VERDADE: 1 NAS 3 LINHAS. LETRA B. PASSOU!",
                "Rodando de verdade... a saída tem um nas três linhas. É a letra B. Passou!")],
    "licao": [("PRA 3 LISTAS DE VERDADE: LIST COMPREHENSION.",
               "Pra ter três listas independentes de verdade, usa list comprehension: uma lista nova pra cada linha da grade.")],
}

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/saida-grade-copiada.wav
TEMPOS = [
    (0.300, 3.760),
    (4.310, 8.910),
    (9.710, 11.870),
    (12.590, 16.660),
    (17.410, 25.250),
    (25.850, 31.660),
    (32.260, 36.140),
    (36.740, 42.350),
    (42.950, 48.050),
    (48.650, 55.280),
]
NARRACAO = [
    (0.260, 3.720, 0.300),
    (4.270, 8.870, 4.310),
    (9.670, 11.830, 9.710),
    (12.550, 16.620, 12.590),
    (17.930, 25.770, 17.410),
    (26.320, 32.130, 25.850),
    (32.580, 36.460, 32.260),
    (37.190, 42.800, 36.740),
    (43.450, 48.550, 42.950),
    (48.860, 55.490, 48.650),
]
RES_T = {"revela": 47.650}
# <<< NARRAÇÃO
