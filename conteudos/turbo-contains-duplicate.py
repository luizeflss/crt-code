# -*- coding: utf-8 -*-
# Conteúdo do vídeo: TURBO #03, dois for aninhados x set (tem repetido?). Correta: B.
# Os tempos são MEDIDOS nesta máquina: python engine/gerar_video_crt.py <este arquivo> --medir
# Depois: --testar | --extras | --stills auto | --checar | render.

META = dict(
    id="turbo-contains-duplicate",
    formato="antes_depois",
    serie="TURBO",
    numero=3,
    titulo="TEM REPETIDO?",
    dificuldade="FÁCIL",
    fonte="LeetCode 217 - Contains Duplicate",
)

EXEMPLO = "dup.py  10 mil números: tem repetido?"

# O código mostrado É o código medido: PREPARO roda antes de cada versão (fora do tempo).
# Nenhum número se repete: é o pior caso da versão lenta (precisa olhar todos os pares).
PREPARO = [
    "v = list(range(10_000))",
]
ANTES = [
    "dup = False",
    "for i in range(len(v)):",
    "    for j in range(i):",
    "        if v[i] == v[j]: dup = True",
]
DEPOIS = [
    "dup = len(set(v)) != len(v)",
]
RESULTADO = "dup"
FOCO_ANTES = (3, "for j in range(i)")
FOCO_DEPOIS = (1, "set(v)")
RODAR = "python dup.py"

# As 4 faixas (ajustadas depois do --medir)
OPCOES = {
    "A": (0, 10_000, "até 10 mil x"),
    "B": (10_000, 100_000, "de 10 mil a 100 mil x"),
    "C": (100_000, 1_000_000, "de 100 mil a 1 mi x"),
    "D": (1_000_000, float("inf"), "mais de 1 mi x"),
}
CORRETA = "B"
LICAO = "# procurando repetido? use set"

ABERTURA = [
    ("TROQUEI 2 FOR POR 1 SET... E O CÓDIGO VOOU.",
     "Troquei dois for por um set... e o código voou."),
    ("10 MIL NÚMEROS, NENHUM IGUAL. TEM REPETIDO?",
     "O teste: dez mil números, nenhum repetido. As duas versões procuram um par igual... e dão a mesma resposta."),
    ("ANTES: CADA PAR. DEPOIS: UM SET. QUANTAS VEZES?",
     "Antes, compara cada par. Depois, joga tudo num set. Quantas vezes mais rápido fica?"),
    ("PAUSA, CHUTA E COMENTA: A, B, C OU D?",
     "Pausa... chuta... e comenta: A, B, C ou D?"),
]
RESOLUCAO = {
    "antes": [("O 2º FOR COMPARA CADA UM COM TODOS OS ANTERIORES.",
               "O segundo for compara cada número com todos os anteriores... são quase cinquenta milhões de comparações."),
              ("RODANDO A LENTA... O CRONÔMETRO CORRE.",
               "Rodando a versão lenta... o cronômetro corre... e corre... e para em quase três segundos.")],
    "depois": [("SET(V) É UMA TABELA HASH: REPETIDO NÃO ENTRA.",
                "O set é uma tabela hash, e repetido não entra... se o tamanho diminuir, tinha repetido."),
               ("RODANDO A RÁPIDA: 0,115 MS.",
                "Agora a versão rápida, com os mesmos números... cento e quinze milionésimos de segundo.")],
    "placar": [("26 MIL X MAIS RÁPIDO. LETRA B. PASSOU!",
                "Dividindo um tempo pelo outro... vinte e seis mil vezes mais rápido. Mesma resposta, outra estrutura. Letra B. Passou!")],
    "licao": [("PROCURANDO REPETIDO? USE SET.",
               "A regra: pra achar repetido, não compara par por par... deixa o set fazer isso numa passada só.")],
}

POST_TAGS = ["#leetcode217", "#set", "#performance"]

# >>> MEDIÇÃO (gerado por gerar_video_crt.py --medir; não editar à mão)
# Python 3.15.1 | AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD | 2026-11-19 | melhor de 3
MEDICAO = dict(antes=2.984121, depois=0.00011472)
# <<< MEDIÇÃO
