# -*- coding: utf-8 -*-
# Conteúdo do vídeo: QUIZ #03, Best Time to Buy and Sell Stock (fonte: LeetCode 121). Correta: D.
# Renderize com: python engine/gerar_video_crt.py conteudos/quiz-best-time-stock.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="quiz-best-time-stock",
    formato="quiz",
    serie="QUIZ",
    numero=3,
    titulo="COMPRA BARATO, VENDE CARO",
    dificuldade="FÁCIL",
    fonte="LeetCode 121 - Best Time to Buy and Sell Stock",
)

# Linha 3 do cabeçalho: arquivo + o exemplo que derruba a opção A (e o gancho)
EXEMPLO = "lucro.py  [7,1,5,3,6,4] -> 5"

# 4 opções quase iguais (corpo de `def opcao_x(precos):`). Linhas indexadas a partir de 0.
#   A correta calcula o lucro com o menor preço ATÉ AGORA e só depois atualiza o menor.
#   trace: em "precos: [7, 1, 5]", o 1º elemento está na coluna 9 (e cada um anda 3).
OPTIONS = {
    "A": dict(  # falha: o menor da lista inteira inclui preços do futuro (vende antes de comprar)
        code=["menor, lucro = min(precos), 0",
              "for p in precos:",
              "    lucro = max(lucro, p - menor)",
              "    menor = min(menor, p)",
              "return lucro"],
        ok=False, mark=[0],
        focus=[(0, "min(precos)")],
        trace=[("precos: [7, 1, 5, 3, 6, 4]", "            ^  min(precos) = 1"),
               ("precos: [7, 1, 5, 3, 6, 4]", "         ^  p = 7: 7 - 1 = 6"),
               ("vendeu a 7 ANTES de comprar a 1", "-> return 6")],
        cmd="opcao_a([7, 1, 5, 3, 6, 4])",
        res="-> 6  ESPERADO 5"),
    "B": dict(  # falha: sem o max, o lucro de cada dia apaga o melhor
        code=["menor, lucro = precos[0], 0",
              "for p in precos:",
              "    lucro = p - menor",
              "    menor = min(menor, p)",
              "return lucro"],
        ok=False, mark=[2],
        focus=[(2, "lucro = p - menor")],
        trace=[("precos: [2, 9, 1]", "            ^  lucro = 9 - 2 = 7"),
               ("precos: [2, 9, 1]", "               ^  lucro = 1 - 2 = -1"),
               ("sem o max, o 7 foi apagado", "-> return -1")],
        cmd="opcao_b([2, 9, 1])",
        res="-> -1  ESPERADO 7"),
    "C": dict(  # falha: `menor = p` guarda só o preço de ontem e perde o mínimo
        code=["menor, lucro = precos[0], 0",
              "for p in precos:",
              "    lucro = max(lucro, p - menor)",
              "    menor = p",
              "return lucro"],
        ok=False, mark=[3],
        focus=[(3, "menor = p")],
        trace=[("precos: [1, 5, 9]", "            ^  5 - 1 = 4   menor = 5"),
               ("precos: [1, 5, 9]", "               ^  9 - 5 = 4"),
               ("o 1 do começo foi esquecido", "o certo: 9 - 1 = 8")],
        cmd="opcao_c([1, 5, 9])",
        res="-> 4  ESPERADO 8"),
    "D": dict(  # CORRETA: lucro com o menor até agora; depois atualiza o menor
        code=["menor, lucro = precos[0], 0",
              "for p in precos:",
              "    lucro = max(lucro, p - menor)",
              "    menor = min(menor, p)",
              "return lucro"],
        ok=True, mark=[2, 3],
        focus=[(2, "max(lucro, p - menor)"), (3, "min(menor, p)")],
        trace=[("[7,1,5,3,6,4] -> 5  OK", ""),
               ("[7,1,5,3,6,4] -> 5  OK", "[7,6,4,3,1]   -> 0  OK"),
               ("[7,6,4,3,1]   -> 0  OK", "[2,9,1]       -> 7  OK"),
               ("[2,9,1]       -> 7  OK", "[1,5,9]       -> 8  OK"),
               ("[1,5,9]       -> 8  OK", "[5]           -> 0  OK")],
        cmd="rodar_testes(opcao_d)",
        res="-> 5/5 OK  ::  O(n)"),
}

# Resolução: 3 incorretas primeiro, a correta por último (a A, do gancho, fecha as erradas).
ORDEM = ["B", "C", "A", "D"]

# Falas: (legenda do LOG, texto falado). A 1ª é o gancho (segundo 0).
ABERTURA = [
    ("1 DESSES CÓDIGOS VENDE ANTES DE COMPRAR.",
     "Um desses códigos vende a ação... antes de comprar."),
    ("PREÇO POR DIA. COMPRA, DEPOIS VENDE: QUAL O MAIOR LUCRO?",
     "O desafio: o preço da ação em cada dia. Compra, depois vende... e devolve o maior lucro."),
    ("[7,1,5,3,6,4]: COMPRA A 1, VENDE A 6. LUCRO 5.",
     "Sete, um, cinco, três, seis, quatro: compra a um, vende a seis. Lucro cinco."),
    ("SÓ 1 DESSAS 4 FUNCIONA. PAUSA, ESCOLHE E COMENTA: A, B, C OU D?",
     "Só uma dessas quatro funciona. Pausa... escolhe... e comenta: A, B, C ou D?"),
]
# 2 falas por opção: 1ª = o bug (câmera no trecho); 2ª = o teste (termina no resultado).
RESOLUCAO = {
    "B": [("OPÇÃO B ESQUECEU O MAX: CADA DIA APAGA O LUCRO.",
           "Opção B esqueceu o max: cada dia apaga o lucro anterior."),
          ("EM [2,9,1], O 7 SOME... E ELA DEVOLVE -1.",
           "Em dois, nove, um, o sete some... e ela devolve menos um.")],
    "C": [("OPÇÃO C GUARDA SÓ O PREÇO DE ONTEM. O MENOR SE PERDE.",
           "Opção C guarda só o preço de ontem... e perde o menor."),
          ("EM [1,5,9], O CERTO É 8... E ELA DEVOLVE 4.",
           "Em um, cinco, nove, o certo é oito... e ela devolve quatro.")],
    "A": [("OPÇÃO A PEGA O MENOR DA LISTA TODA. ATÉ DO FUTURO.",
           "Opção A pega o menor da lista inteira... até do futuro."),
          ("NO EXEMPLO, VENDE A 7 ANTES DE COMPRAR A 1: 6.",
           "No exemplo, vende a sete antes de comprar a um... e devolve seis.")],
    "D": [("SOBROU A D: PRIMEIRO O LUCRO, SÓ DEPOIS O MENOR.",
           "Sobrou a D. Primeiro calcula o lucro... e só depois atualiza o menor."),
          ("UMA PASSADA, SEM OLHAR O FUTURO: O(N). PASSOU!",
           "Uma passada só, sem olhar pro futuro: O de N. Passou!")],
}

# Resultado com mais de 1 palavra: o FALHOU cai no começo dele ("menos um").
RES_PALAVRAS = {"B": 2}

POST_TAGS = ["#leetcode121", "#bolsadevalores", "#algoritmos"]

# ---- teste de verdade (--testar) -----------------------------------------
ASSINATURA = "precos"


def referencia(precos):
    # força bruta: todo par (compra no dia i, vende num dia j depois)
    melhor = 0
    for i in range(len(precos)):
        for j in range(i + 1, len(precos)):
            melhor = max(melhor, precos[j] - precos[i])
    return melhor


def gerar_caso(rng):
    # como no LeetCode: pelo menos 1 dia; preços pequenos para os bugs aparecerem
    return ([rng.randint(0, 9) for _ in range(rng.randint(1, 8))],)


CASOS_FIXOS = [([7, 1, 5, 3, 6, 4],), ([7, 6, 4, 3, 1],), ([2, 9, 1],), ([1, 5, 9],), ([5],),
               ([2, 4, 1],), ([3, 3],), ([1, 2],)]
