# -*- coding: utf-8 -*-
# Conteúdo do vídeo: QUIZ #02, Valid Parentheses (fonte: LeetCode 20). Correta: C.
# Renderize com: python engine/gerar_video_crt.py conteudos/quiz-valid-parentheses.py [--testar|--extras|--stills|--checar]

META = dict(
    id="quiz-valid-parentheses",
    formato="quiz",
    serie="QUIZ",
    numero=2,
    titulo="OS PARÊNTESES FECHAM?",
    dificuldade="FÁCIL",
    fonte="LeetCode 20 - Valid Parentheses",
)

# Linha 3 do cabeçalho: arquivo + o exemplo que derruba a opção D (e o gancho)
EXEMPLO = 'valido.py  "((" -> False'

# 4 opções quase iguais (corpo de `def opcao_x(s):`). Linhas indexadas a partir de 0.
#   A correta empilha o FECHAMENTO esperado e, no fim, exige a pilha vazia.
#   trace: em 's: "()"', o 1º caractere está na coluna 4.
OPTIONS = {
    "A": dict(  # falha: empilha o próprio caractere de abertura e compara com o fechamento
        code=['par = {"(": ")", "[": "]", "{": "}"}',
              "pilha = []",
              "for c in s:",
              "    if c in par: pilha.append(c)",
              "    elif not pilha or pilha.pop() != c:",
              "        return False",
              "return not pilha"],
        ok=False, mark=[3],
        focus=[(3, "pilha.append(c)")],
        trace=[('s: "()"', "    ^  pilha = ['(']"),
               ('s: "()"', "     ^  pop '(' != ')'"),
               ("'(' nunca é igual a ')'", "-> return False")],
        cmd='opcao_a("()")',
        res="-> False  ESPERADO True"),
    "B": dict(  # falha: `pilha and` pula o fechamento quando a pilha está vazia
        code=['par = {"(": ")", "[": "]", "{": "}"}',
              "pilha = []",
              "for c in s:",
              "    if c in par: pilha.append(par[c])",
              "    elif pilha and pilha.pop() != c:",
              "        return False",
              "return not pilha"],
        ok=False, mark=[4],
        focus=[(4, "pilha and")],
        trace=[('s: "())"', "     ^  pop ')' == ')'  pilha = []"),
               ('s: "())"', "      ^  pilha vazia: o and pula"),
               ("nada devolve False", "fim: return not [] -> True")],
        cmd='opcao_b("())")',
        res="-> True  ESPERADO False"),
    "C": dict(  # CORRETA: empilha o fechamento esperado; no fim, pilha vazia
        code=['par = {"(": ")", "[": "]", "{": "}"}',
              "pilha = []",
              "for c in s:",
              "    if c in par: pilha.append(par[c])",
              "    elif not pilha or pilha.pop() != c:",
              "        return False",
              "return not pilha"],
        ok=True, mark=[3, 6],
        focus=[(3, "pilha.append(par[c])"), (6, "return not pilha")],
        trace=[('"()"       -> True   OK', ""),
               ('"()"       -> True   OK', '"()[]{}"   -> True   OK'),
               ('"()[]{}"   -> True   OK', '"(]"       -> False  OK'),
               ('"(]"       -> False  OK', '"([)]"     -> False  OK'),
               ('"([)]"     -> False  OK', '"{[]}"     -> True   OK')],
        cmd="rodar_testes(opcao_c)",
        res="-> 5/5 OK  ::  O(n)"),
    "D": dict(  # falha: `return True` ignora o que sobrou na pilha
        code=['par = {"(": ")", "[": "]", "{": "}"}',
              "pilha = []",
              "for c in s:",
              "    if c in par: pilha.append(par[c])",
              "    elif not pilha or pilha.pop() != c:",
              "        return False",
              "return True"],
        ok=False, mark=[6],
        focus=[(6, "return True")],
        trace=[('s: "(("', "    ^  pilha = [')']"),
               ('s: "(("', "     ^  pilha = [')', ')']"),
               ("fim do for: sobraram 2", "return True ignora a pilha")],
        cmd='opcao_d("((")',
        res="-> True  ESPERADO False"),
}

# Resolução: 3 incorretas primeiro, a correta por último.
ORDEM = ["D", "A", "B", "C"]

# Falas: (legenda do LOG, texto falado). A 1ª é o gancho (segundo 0).
ABERTURA = [
    ("2 PARÊNTESES ABERTOS... E A FUNÇÃO APROVA.",
     "Dois parênteses abertos... e a função aprova."),
    ("PARÊNTESES, COLCHETES E CHAVES: TUDO FECHA NA ORDEM CERTA?",
     "O desafio: parênteses, colchetes e chaves... tudo precisa fechar na ordem certa."),
    ('"[()]" -> TRUE.  "((" -> FALSE.',
     "Abre colchete, abre parêntese, fecha os dois: True. Dois abertos sem fechar: False."),
    ("SÓ 1 DESSAS 4 FUNCIONA. PAUSA, ESCOLHE E COMENTA: A, B, C OU D?",
     "Só uma dessas quatro funciona. Pausa... escolhe... e comenta: A, B, C ou D?"),
]
# 2 falas por opção: 1ª = o bug (câmera no trecho); 2ª = o teste (termina no resultado).
RESOLUCAO = {
    "D": [("OPÇÃO D TERMINA COM RETURN TRUE. A PILHA É IGNORADA.",
           "Opção D termina com return True... e ignora o que sobrou na pilha."),
          ('EM "((", NADA FECHA... E ELA DEVOLVE TRUE.',
           "Em dois parênteses abertos, nada fecha... e ela devolve True.")],
    "A": [("OPÇÃO A EMPILHA O PRÓPRIO C, NÃO O PAR DELE.",
           "Opção A empilha a própria abertura... e depois compara com o fechamento."),
          ("EM \"()\", '(' NUNCA É IGUAL A ')': FALSE.",
           "Em abre e fecha parêntese, os dois nunca são iguais... e ela devolve False.")],
    "B": [("OPÇÃO B USA 'PILHA AND': PILHA VAZIA PULA O FECHAMENTO.",
           "Opção B usa pilha and: com a pilha vazia, o fechamento passa batido."),
          ("EM \"())\", O ÚLTIMO ')' SOBRA: TRUE.",
           "Em abre, fecha, fecha... o último fecha sobra, e ela devolve True.")],
    "C": [("SOBROU A C: EMPILHA O FECHAMENTO E EXIGE PILHA VAZIA.",
           "Sobrou a C. Empilha o fechamento que espera... e, no fim, só aprova com a pilha vazia."),
          ("CADA CARACTERE ENTRA E SAI 1 VEZ: O(N). PASSOU!",
           "Cada caractere entra e sai uma vez: O de N. Passou!")],
}

POST_TAGS = ["#validparentheses", "#pilha", "#leetcode20"]

# ---- teste de verdade (--testar) -----------------------------------------
ASSINATURA = "s"


def referencia(s):
    fecha = {")": "(", "]": "[", "}": "{"}
    pilha = []
    for c in s:
        if c in "([{":
            pilha.append(c)
        else:
            if not pilha or pilha[-1] != fecha[c]:
                return False
            pilha.pop()
    return len(pilha) == 0


def gerar_caso(rng):
    # metade válida (montada aninhando pares), metade aleatória; 1 a 10 caracteres
    if rng.random() < 0.5:
        s = ""
        for _ in range(rng.randint(1, 5)):
            a, b = rng.choice(["()", "[]", "{}"])
            s = rng.choice([a + s + b, s + a + b, a + b + s])
        return (s,)
    return ("".join(rng.choice("()[]{}") for _ in range(rng.randint(1, 10))),)


CASOS_FIXOS = [("()",), ("()[]{}",), ("(]",), ("([)]",), ("{[]}",), ("((",), ("())",), (")",), ("[()]",)]

# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)
# WAV: entrada/quiz-valid-parentheses.wav
TEMPOS = [
    (0.300, 3.040),
    (3.630, 8.830),
    (9.170, 15.020),
    (15.440, 21.340),
    (22.090, 26.580),
    (26.990, 30.570),
    (31.170, 35.330),
    (35.640, 39.850),
    (40.450, 45.280),
    (45.630, 49.390),
    (49.990, 55.450),
    (55.940, 59.770),
]
NARRACAO = [
    (0.250, 2.990, 0.300),
    (3.580, 8.780, 3.630),
    (9.120, 14.970, 9.170),
    (15.390, 21.290, 15.440),
    (21.680, 26.170, 22.090),
    (26.580, 30.160, 26.990),
    (30.670, 34.830, 31.170),
    (35.140, 39.350, 35.640),
    (40.010, 44.840, 40.450),
    (45.190, 48.950, 45.630),
    (49.570, 55.030, 49.990),
    (55.520, 59.350, 55.940),
]
RES_T = {"D": 30.181, "A": 39.514, "B": 49.059, "C": 59.390}
# <<< NARRAÇÃO
