# -*- coding: utf-8 -*-
# Conteúdo do vídeo: TURBO #01, busca em lista x set. Correta: D (mais de 1000x).
# Os tempos são MEDIDOS nesta máquina: python engine/gerar_video_crt.py <este arquivo> --medir
# Depois: --testar | --extras | --stills auto | --checar | render.

META = dict(
    id="turbo-in-lista-vs-set",
    formato="antes_depois",
    serie="TURBO",
    numero=1,
    titulo="LISTA OU SET?",
    dificuldade="FÁCIL",
    fonte="python: busca com in",
)

EXEMPLO = "busca.py  25 mil buscas em 25 mil itens"

# O código mostrado É o código medido: PREPARO roda antes de cada versão (fora do tempo).
PREPARO = [
    "dados = list(range(25_000))",
    "alvos = range(0, 50_000, 2)",
]
ANTES = [
    "n = sum(x in dados for x in alvos)",
]
DEPOIS = [
    "conj = set(dados)",
    "n = sum(x in conj for x in alvos)",
]
RESULTADO = "n"                       # a variável que as 2 versões precisam calcular igual
# alvo do zoom em cada versão: (linha dentro do bloco, a partir de 1; trecho)
FOCO_ANTES = (1, "x in dados")
FOCO_DEPOIS = (1, "set(dados)")
RODAR = "python busca.py"             # vira "python busca.py antes" / "... depois"

# As 4 faixas de "quantas vezes mais rápido": (mínimo, máximo exclusivo, rótulo)
OPCOES = {
    "A": (0, 10, "até 10x"),
    "B": (10, 100, "de 10x a 100x"),
    "C": (100, 1000, "de 100x a 1000x"),
    "D": (1000, float("inf"), "mais de 1000x"),
}
CORRETA = "D"
LICAO = "# busca repetida? use set"

# Falas: (legenda do LOG, texto falado). A 1ª é o gancho (sem entregar a resposta).
ABERTURA = [
    ("MUDEI 1 LINHA E FICOU ABSURDAMENTE MAIS RÁPIDO.",
     "Mudei uma linha... e esse código ficou absurdamente mais rápido."),
    ("25 MIL BUSCAS NUMA LISTA DE 25 MIL NÚMEROS.",
     "O teste: vinte e cinco mil buscas, numa lista de vinte e cinco mil números... e as duas versões dão o mesmo resultado."),
    ("ANTES COM LISTA, DEPOIS COM SET. QUANTAS VEZES?",
     "Antes com lista, depois com set. Quantas vezes mais rápido fica?"),
    ("PAUSA, CHUTA E COMENTA: A, B, C OU D?",
     "Pausa... chuta... e comenta: A, B, C ou D?"),
]
# antes/depois: 2 falas (o porquê, no zoom; a execução, terminando no tempo medido)
RESOLUCAO = {
    "antes": [("X IN LISTA OLHA ITEM POR ITEM, DO COMEÇO.",
               "Na lista, x in dados olha item por item, do começo ao fim... em cada uma das buscas."),
              ("RODANDO A LENTA... O CRONÔMETRO CORRE.",
               "Rodando a versão lenta... o cronômetro corre... e corre... e para em quase três segundos.")],
    "depois": [("SET(DADOS) VIRA UMA TABELA HASH.",
                "A versão rápida transforma a lista num set: uma tabela hash, que pula direto pro item."),
               ("RODANDO A RÁPIDA: 1,4 MILÉSIMO.",
                "Agora a versão rápida, com o mesmo trabalho... um vírgula quatro milésimo de segundo.")],
    "placar": [("QUASE 2000X MAIS RÁPIDO: LETRA D. PASSOU!",
                "Dividindo um tempo pelo outro... quase duas mil vezes mais rápido. Mesma resposta, outra estrutura. Letra D. Passou!")],
    "licao": [("BUSCA REPETIDA NA MESMA COLEÇÃO? USE SET.",
               "A regra: se você vai buscar muitas vezes na mesma coleção, transforma em set uma vez, antes do laço.")],
}

# >>> MEDIÇÃO (gerado por gerar_video_crt.py --medir; não editar à mão)
# Python 3.15.1 | AMD64 Family 25 Model 80 Stepping 0, AuthenticAMD | 2026-11-15 | melhor de 3
MEDICAO = dict(antes=2.725931, depois=0.00140363)
# <<< MEDIÇÃO

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/turbo-in-lista-vs-set.wav
TEMPOS = [
    (0.300, 4.420),
    (4.750, 11.310),
    (11.860, 15.210),
    (15.860, 19.280),
    (20.160, 25.760),
    (26.360, 32.390),
    (32.990, 37.310),
    (37.840, 42.740),
    (43.340, 49.940),
    (50.540, 57.040),
]
NARRACAO = [
    (0.170, 4.290, 0.300),
    (4.620, 11.180, 4.750),
    (11.730, 15.080, 11.860),
    (15.730, 19.150, 15.860),
    (20.070, 25.670, 20.160),
    (26.290, 32.320, 26.360),
    (33.110, 37.430, 32.990),
    (37.960, 42.860, 37.840),
    (43.410, 50.010, 43.340),
    (50.400, 56.900, 50.540),
]
RES_T = {"antes": 31.942, "depois": 42.320, "placar": 49.480}
# <<< NARRAÇÃO
