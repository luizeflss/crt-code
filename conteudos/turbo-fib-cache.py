# -*- coding: utf-8 -*-
# Conteúdo do vídeo: TURBO #02, Fibonacci recursivo x @cache. Correta: B.
# Os tempos são MEDIDOS nesta máquina: python engine/gerar_video_crt.py <este arquivo> --medir
# Depois: --testar | --extras | --stills auto | --checar | render.

META = dict(
    id="turbo-fib-cache",
    formato="antes_depois",
    serie="TURBO",
    numero=2,
    titulo="UMA LINHA DE CACHE",
    dificuldade="FÁCIL",
    fonte="LeetCode 509 - Fibonacci Number",
)

EXEMPLO = "fib.py  fib(38) recursivo, sem e com cache"

# O código mostrado É o código medido: PREPARO roda antes de cada versão (fora do tempo).
PREPARO = [
    "from functools import cache",
]
ANTES = [
    "def fib(k):",
    "    if k < 2: return k",
    "    return fib(k - 1) + fib(k - 2)",
    "n = fib(38)",
]
DEPOIS = [
    "@cache",
    "def fib(k):",
    "    if k < 2: return k",
    "    return fib(k - 1) + fib(k - 2)",
    "n = fib(38)",
]
RESULTADO = "n"
FOCO_ANTES = (3, "fib(k - 1) + fib(k - 2)")
FOCO_DEPOIS = (1, "@cache")
RODAR = "python fib.py"

# As 4 faixas (ajustadas depois do --medir)
OPCOES = {
    "A": (0, 1_000, "até 1000x"),
    "B": (1_000, 1_000_000, "de 1000x a 1 mi x"),
    "C": (1_000_000, 100_000_000, "de 1 mi x a 100 mi x"),
    "D": (100_000_000, float("inf"), "mais de 100 mi x"),
}
CORRETA = "B"
LICAO = "# recursão que repete? @cache"

ABERTURA = [
    ("UMA LINHA. E O CÓDIGO VOOU.",
     "Uma linha a mais... e esse código simplesmente voou."),
    ("FIB(38): O 38º NÚMERO DE FIBONACCI, RECURSIVO.",
     "O teste: calcular o trigésimo oitavo número de Fibonacci, do jeito recursivo... e as duas versões dão o mesmo número."),
    ("A DIFERENÇA? SÓ UM @CACHE EM CIMA DO DEF.",
     "A única diferença é um arroba cache em cima do def. Quantas vezes mais rápido fica?"),
    ("PAUSA, CHUTA E COMENTA: A, B, C OU D?",
     "Pausa... chuta... e comenta: A, B, C ou D?"),
]
RESOLUCAO = {
    "antes": [("CADA FIB CHAMA 2 FIBS. E RECALCULA TUDO.",
               "Sem cache, cada fib chama outros dois... e os mesmos valores são recalculados milhões de vezes."),
              ("RODANDO A LENTA... O CRONÔMETRO CORRE.",
               "Rodando a versão lenta... o cronômetro corre... e corre... e para em quase três segundos.")],
    "depois": [("@CACHE GUARDA CADA RESULTADO 1 VEZ.",
                "Com o arroba cache, cada resultado é calculado uma vez só... e fica guardado pra próxima chamada."),
               ("RODANDO A RÁPIDA: 0,007 MS.",
                "Agora a versão rápida, com o mesmo número... sete milionésimos de segundo.")],
    "placar": [("QUASE 400 MIL X MAIS RÁPIDO. LETRA B. PASSOU!",
                "Dividindo um tempo pelo outro... quase quatrocentas mil vezes mais rápido. Mesmo resultado, uma linha a mais. Letra B. Passou!")],
    "licao": [("RECURSÃO QUE REPETE CONTA? USE @CACHE.",
               "A regra: se a recursão calcula a mesma coisa várias vezes, um cache resolve tudo com uma linha só.")],
}

# >>> MEDIÇÃO (gerado por gerar_video_crt.py --medir; não editar à mão)
# Python 3.15.1 | AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD | 2026-11-15 | melhor de 3
MEDICAO = dict(antes=2.871464, depois=0.00000731)
# <<< MEDIÇÃO
