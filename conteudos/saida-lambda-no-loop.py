# -*- coding: utf-8 -*-
# Conteúdo do vídeo: SAÍDA #02, três lambdas num for (closure tardia). Correta: A.
# Renderize com: python engine/gerar_video_crt.py conteudos/saida-lambda-no-loop.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="saida-lambda-no-loop",
    formato="saida_misteriosa",
    serie="SAÍDA",
    numero=2,
    titulo="TRÊS LAMBDAS, UM NÚMERO",
    dificuldade="MÉDIO",
    fonte="python: closure tardia (lambda no for)",
)

EXEMPLO = "lambdas.py  o que sai no print?"

CODIGO = [
    "fs = []",
    "for i in range(3):",
    "    fs.append(lambda: i)",
    "print([f() for f in fs])",
]

OPCOES = {
    "A": "[2, 2, 2]",
    "B": "[0, 1, 2]",
    "C": "[0, 0, 0]",
    "D": "[3, 3, 3]",
}
CORRETA = "A"

PASSOS = [
    dict(linha=3, trecho="lambda: i",
         vars=("lambda: i guarda o NOME i", "o valor só é lido na chamada")),
    dict(linha=2, trecho="range(3)",
         vars=("i = 0, 1, 2... e o for acaba", "depois do for: i = 2")),
    dict(linha=4, trecho="f()",
         vars=("cada f() lê o i AGORA", "f0, f1, f2 -> i = 2")),
]
ELIMINA = ["C", "D", "B"]
RODAR = dict(cmd="python lambdas.py")
LICAO = dict(linha=3, correcao="    fs.append(lambda i=i: i)",
             saida="[0, 1, 2]")

ABERTURA = [
    ("4 LINHAS, 3 LAMBDAS. QUASE TODO MUNDO ERRA.",
     "Quatro linhas, três lambdas... e quase todo mundo erra a saída."),
    ("UM FOR CRIA 3 LAMBDAS. CADA UMA DEVOLVE O I.",
     "Um for cria três lambdas, uma por volta... e cada uma devolve o i."),
    ("NO FIM, CHAMO AS 3. QUAL SAÍDA APARECE?",
     "No fim, eu chamo as três. Qual dessas quatro saídas aparece na tela?"),
    ("PAUSA, ESCOLHE E COMENTA: A, B, C OU D?",
     "Pausa... escolhe... e comenta: A, B, C ou D?"),
]
RESOLUCAO = {
    "passo1": [("A LAMBDA GUARDA O NOME I, NÃO O VALOR.",
                "Passo a passo. A lambda não copia o valor do i... ela guarda só o nome, pra ler depois.")],
    "passo2": [("O FOR ACABA E O I FICA PARADO NO 2.",
                "O for roda zero, um, dois... e termina com o i parado no dois.")],
    "passo3": [("SÓ AGORA AS LAMBDAS LEEM O I: TODAS VEEM 2.",
                "Só agora as lambdas são chamadas... e todas leem o mesmo dois.")],
    "elimina": [("C E D NÃO ACONTECEM. B É O QUE TODO MUNDO ESPERA.",
                 "C e D não acontecem: o zero não fica, e o três nunca chega. A B é o que todo mundo espera... mas não é o que o Python faz.")],
    "revela": [("RODANDO DE VERDADE: 2, 2, 2. LETRA A. PASSOU!",
                "Rodando de verdade... dois, dois, dois. É a letra A. Passou!")],
    "licao": [("PRA GUARDAR O VALOR: LAMBDA I=I: I.",
               "Pra guardar o valor de cada volta, usa um parâmetro padrão: lambda i igual a i.")],
}

POST_TAGS = ["#lambda", "#closure"]

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/saida-lambda-no-loop.wav
TEMPOS = [
    (0.300, 4.620),
    (4.917, 9.347),
    (10.029, 14.119),
    (14.919, 19.399),
    (20.149, 25.809),
    (26.529, 31.299),
    (32.019, 36.049),
    (36.769, 44.119),
    (44.839, 48.149),
    (48.869, 54.849),
]
NARRACAO = [
    (0.180, 4.500, 0.300),
    (4.770, 9.200, 4.917),
    (9.820, 13.910, 10.029),
    (14.690, 19.170, 14.919),
    (20.380, 26.040, 20.149),
    (26.590, 31.360, 26.529),
    (32.010, 36.040, 32.019),
    (36.670, 44.020, 36.769),
    (44.810, 48.120, 44.839),
    (48.640, 54.620, 48.869),
]
RES_T = {"revela": 47.796}
# <<< NARRAÇÃO
