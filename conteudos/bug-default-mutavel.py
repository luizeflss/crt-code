# -*- coding: utf-8 -*-
# Conteúdo do vídeo: BUG #02, argumento padrão mutável (fonte: Python).
# O culpado é o append (linha 3), que mexe na lista padrão criada uma vez só no def.
# As linhas "estranhas" (strip().lower() e not in) são inocentes.
# O --testar chama pedido("pão") e pedido("sal") nos CASOS_FIXOS antes do teste da tela,
# então o pedido("ovo") mostrado é a 3ª chamada que usa a lista padrão.
# Renderize com: python engine/gerar_video_crt.py conteudos/bug-default-mutavel.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="bug-default-mutavel",
    formato="bug_hunt",
    serie="BUG",
    numero=2,
    titulo="A LISTA QUE LEMBRA",
    dificuldade="FÁCIL",
    fonte="Python - argumento padrão mutável",
)

EXEMPLO = "pedido.py  'ovo' -> ['ovo']"

DEF = "def pedido(item, itens=[]):"
CODIGO = [
    "item = item.strip().lower()",
    "if item not in itens:",
    "    itens.append(item)",
    "return itens",
]

# 1) o teste que falha (3ª chamada com a lista padrão: antes vieram "pão" e "sal")
TESTE = dict(cmd='pedido("ovo")',
             res="-> ['pão', 'sal', 'ovo']  ESPERADO ['ovo']")
# 2) suspeitos inocentados, na ordem em que a câmera visita: (linha, trecho)
SUSPEITAS = [(1, "strip().lower()"), (2, "not in")]
# 3) o bug, o trace e a linha corrigida
BUG = dict(linha=3, trecho="itens.append(item)",
           correcao="    itens = itens + [item]",
           cmd='passo_a_passo("pão", "sal", "ovo")',
           trace=[("1ª: pedido('pão') -> ['pão']", "a lista padrão agora tem 'pão'"),
                  ("2ª: pedido('sal') -> ['pão', 'sal']", "é a MESMA lista, criada no def"),
                  ("3ª: pedido('ovo')", "-> ['pão', 'sal', 'ovo']")])
# 4) depois da correção, os testes rolando
TESTES_OK = dict(cmd="rodar_testes(pedido)",
                 trace=[("pedido('pão')     -> ['pão']  OK", ""),
                        ("pedido('pão')     -> ['pão']  OK", "pedido('sal')     -> ['sal']  OK"),
                        ("pedido('sal')     -> ['sal']  OK", "pedido(' Ovo ')   -> ['ovo']  OK"),
                        ("pedido(' Ovo ')   -> ['ovo']  OK", "pedido('PÃO', []) -> ['pão']  OK"),
                        ("pedido('PÃO', []) -> ['pão']  OK", "pedido('sal', ['sal']) -> ['sal']")],
                 res="-> 5/5 OK  ::  O(n)")

ABERTURA = [
    ("CHAMEI 2 VEZES. A LISTA LEMBROU.",
     "Chamei duas vezes. A lista lembrou da primeira."),
    ("PEDIDO LIMPA O ITEM E PÕE NA LISTA, SEM REPETIR.",
     "A função pedido limpa o nome do item... e coloca na lista, sem repetir."),
    ("PEDIDO NOVO COMEÇA VAZIO: 'OVO' -> ['ovo'].",
     "Cada pedido novo começa vazio: ovo vira uma lista só com ovo."),
    ("ONDE ESTÁ O BUG? PAUSA E COMENTA A LINHA.",
     "Onde está o bug? Pausa... e comenta o número da linha."),
]
RESOLUCAO = {
    "teste": [("PÃO, SAL... AGORA 'OVO': SAEM 3 ITENS.",
               "Pedi pão, depois sal. Agora, rodando com ovo... a saída é pão, sal, ovo.")],
    "s1": [("SUSPEITO 1: LINHA 1, STRIP E LOWER. SÓ LIMPA. CERTO.",
            "Primeiro suspeito: a linha um, strip e lower. Parece exagero... mas só limpa o texto. Certo.")],
    "s2": [("LINHA 2: NOT IN EVITA REPETIDO. CERTO.",
            "A linha dois, com not in, só evita item repetido. Faz sentido... certo também.")],
    "bug": [("O BUG ESTÁ NA LINHA 3: O APPEND MEXE NA LISTA PADRÃO.",
             "O bug está na linha três: o append mexe na lista padrão."),
            ("O [] DO DEF NASCE 1 VEZ SÓ. TODOS USAM A MESMA.",
             "Aquele colchete vazio do def é criado uma vez só, quando o Python lê a função... e toda chamada usa a mesma lista.")],
    "fix": [("CORREÇÃO: ITENS + [ITEM] CRIA UMA LISTA NOVA.",
             "A correção: itens igual a itens mais item... cria uma lista nova, e a padrão fica vazia."),
            ("TESTES DE NOVO: CADA PEDIDO DO ZERO. PASSOU!",
             "Rodando os testes de novo: agora cada pedido começa do zero... Passou!")],
}
# o resultado do teste tem 3 palavras ("pão, sal, ovo"): o FALHOU cai na 1ª
RES_PALAVRAS = {"teste": 3}

POST_TAGS = ["#argumentopadrao", "#mutavel"]

# ---- teste de verdade (--testar) -----------------------------------------


def referencia(item, itens=None):
    itens = list(itens) if itens else []
    item = item.strip().lower()
    if item not in itens:
        itens.append(item)
    return itens


_ITENS = ["pão", "sal", "ovo", "leite", "café"]


def gerar_caso(rng):
    # sempre com a lista explícita: só os CASOS_FIXOS usam a lista padrão
    item = rng.choice(_ITENS)
    item = rng.choice([item, item.upper(), " " + item, item.title() + " "])
    return (item, rng.sample(_ITENS, rng.randint(0, 4)))


# as 2 primeiras chamadas usam a lista padrão (a 2ª já falha com o bug);
# o pedido("ovo") da tela é a 3ª.
CASOS_FIXOS = [("pão",), ("sal",), (" Ovo ", []), ("PÃO", []), ("sal", ["sal"]), ("ovo", ["pão"])]

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/bug-default-mutavel.wav
TEMPOS = [
    (0.300, 3.090),
    (3.700, 8.390),
    (9.100, 12.960),
    (13.760, 17.300),
    (18.060, 23.970),
    (24.570, 30.600),
    (31.200, 36.510),
    (37.110, 40.520),
    (40.900, 47.800),
    (48.400, 54.430),
    (55.030, 59.480),
]
NARRACAO = [
    (0.170, 2.960, 0.300),
    (3.570, 8.260, 3.700),
    (8.970, 12.830, 9.100),
    (13.630, 17.170, 13.760),
    (17.780, 23.690, 18.060),
    (24.490, 30.520, 24.570),
    (31.250, 36.560, 31.200),
    (37.200, 40.610, 37.110),
    (40.990, 47.890, 40.900),
    (48.780, 54.810, 48.400),
    (55.450, 59.900, 55.030),
]
RES_T = {"teste": 22.826, "fix": 59.130}
# <<< NARRAÇÃO
