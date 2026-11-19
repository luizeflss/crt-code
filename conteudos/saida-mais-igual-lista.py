# -*- coding: utf-8 -*-
# Conteúdo do vídeo: SAÍDA #03, alias + "+=" x "+" em listas. Correta: C.
# y = x não copia; y += [3] muda a MESMA lista (o x vê o 3); y = y + [4] cria uma lista
# NOVA (o x não vê o 4). Saída real: [1, 2, 3].
# Renderize com: python engine/gerar_video_crt.py conteudos/saida-mais-igual-lista.py [--testar|--extras|--stills auto|--checar]

META = dict(
    id="saida-mais-igual-lista",
    formato="saida_misteriosa",
    serie="SAÍDA",
    numero=3,
    titulo="QUEM MUDOU O X?",
    dificuldade="FÁCIL",
    fonte="python: alias, += e + em listas",
)

EXEMPLO = "listas.py  o que sai no print(x)?"

CODIGO = [
    "x = [1, 2]",
    "y = x",
    "y += [3]",
    "y = y + [4]",
    "print(x)",
]

OPCOES = {
    "A": "[1, 2]",
    "B": "[1, 2, 3, 4]",
    "C": "[1, 2, 3]",
    "D": "[1, 2, 4]",
}
CORRETA = "C"

# Trace: cada passo = zoom na linha + 2 linhas de variáveis (valores conferidos rodando)
PASSOS = [
    dict(linha=2, trecho="y = x",
         vars=("x -> [1, 2] <- y", "y is x -> True")),
    dict(linha=3, trecho="y += [3]",
         vars=("x -> [1, 2, 3] <- y", "+= muda a MESMA lista")),
    dict(linha=4, trecho="y + [4]",
         vars=("y -> [1, 2, 3, 4]  (NOVA)", "x -> [1, 2, 3]  (a velha)")),
]
# Ordem em que as erradas são riscadas (acompanha a fala da eliminação)
ELIMINA = ["A", "D", "B"]
RODAR = dict(cmd="python listas.py")
# Lição: copiar antes de mexer; o x fica intacto
LICAO = dict(linha=2, correcao="y = x.copy()", saida="[1, 2]")

ABERTURA = [
    ("SÓ MEXI NO Y... E O X MUDOU JUNTO?",
     "Eu só mexi no y... será que o x mudou junto?"),
    ("X = [1, 2] E Y = X. DEPOIS, SÓ O Y MUDA.",
     "O x começa com um e dois. O y recebe o x... e depois só o y muda."),
    ("NO FIM, PRINT(X). QUAL DAS 4 SAÍDAS APARECE?",
     "No fim, imprimo o x. Qual dessas quatro saídas aparece na tela?"),
    ("PAUSA, ESCOLHE E COMENTA: A, B, C OU D?",
     "Pausa... escolhe... e comenta: A, B, C ou D?"),
]
RESOLUCAO = {
    "passo1": [("Y = X NÃO COPIA: SÃO 2 NOMES PRA MESMA LISTA.",
                "Passo a passo. Y igual a x não copia nada... são dois nomes pra mesma lista.")],
    "passo2": [("+= ESTENDE A LISTA NO LUGAR. O X VÊ O 3.",
                "O mais igual estende a lista no lugar... então o x também ganha o três.")],
    "passo3": [("Y + [4] CRIA UMA LISTA NOVA. SÓ O Y VÊ O 4.",
                "Já o y mais quatro cria uma lista nova... e só o y passa a apontar pra ela.")],
    "elimina": [("A ESQUECE O +=. D INVERTE. B É A PEGADINHA.",
                 "Letra A esquece o mais igual. D inverte as regras. E B é a pegadinha: o quatro foi pra uma lista nova, que o x nunca viu.")],
    "revela": [("RODANDO DE VERDADE: [1, 2, 3]. LETRA C. PASSOU!",
                "Rodando de verdade... um, dois, três. É a letra C. Passou!")],
    "licao": [("PRA NÃO MEXER NO X: Y = X.COPY().",
               "Pra mexer no y sem tocar no x, copia antes: y igual a x ponto copy.")],
}

POST_TAGS = ["#listas", "#aliasing", "#maisigual"]
