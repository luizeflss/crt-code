#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerar_video_crt.py: motor do crt_code
=====================================
Renderiza um vídeo vertical (1080x1920, 60 fps, 65 a 70 s) em estética de terminal
CRT P3 âmbar a partir de um arquivo de conteúdo `conteudos/<id>.py`.

  * Grade de caracteres monoespaçada (VT323), respeitando as TikTok Safe Zones
  * Pós CRT: afterglow (tau = 0.1 s), curvatura, bloom, scanlines, vinheta,
    flicker e ruído, tudo calculado de forma determinística
  * Trilha SEM VOZ sintetizada; com entrada/<id>.wav, mixa também a narração

Saídas em saida/<id>/: video_sem_narracao.mp4, video_com_narracao.mp4 (com o WAV),
capa.png, post.txt, roteiro_google_ai_studio.txt e stills/.

Uso (da raiz do repositório, com o venv):
  python engine/gerar_video_crt.py conteudos/<id>.py --testar          testa as 4 opções
  python engine/gerar_video_crt.py conteudos/<id>.py --extras          roteiro, post.txt, capa
  python engine/gerar_video_crt.py conteudos/<id>.py --stills 3,14,24  PNGs de conferência
  python engine/gerar_video_crt.py conteudos/<id>.py --checar          safe zone em todos os frames
  python engine/gerar_video_crt.py conteudos/<id>.py --workers 8       vídeo completo + extras
"""
import os
import sys
import math
import shutil
import argparse
import subprocess
import tempfile
import urllib.request
from bisect import bisect_right

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import signal
from scipy.ndimage import gaussian_filter
from scipy.io import wavfile

# =============================================================================
# 0. FORMATO E SAFE ZONES
# =============================================================================
W, H, FPS = 1080, 1920, 60
SR = 48000

# Medido num print real do TikTok (vídeo exibido em escala ~0,92):
#   barra de busca/abas terminam em y ~200 | legenda do post começa em y ~1735
#   botões da direita ocupam x >= ~907 a partir de y ~900
TOP_SAFE, BOTTOM_SAFE, LEFT_SAFE, RIGHT_SAFE = 220, 330, 50, 170
SAFE_X0, SAFE_X1 = LEFT_SAFE, W - RIGHT_SAFE          # 50 .. 910
SAFE_Y0, SAFE_Y1 = TOP_SAFE, H - BOTTOM_SAFE          # 220 .. 1590

# Níveis de brilho (luminância do fósforo, 0..1). A cor sai da rampa P3.
DIM, NORM, INV, BRIGHT = 0.30, 0.62, 0.80, 1.00
TAU = 0.1                                             # afterglow (s)
POWER_T = 0.30                                        # o CRT liga em 0,3 s; o gancho começa aí

# Duração: o Creator Rewards só paga vídeos com mais de 1 min
DUR_MIN, DUR_MAX = 65.0, 70.0
END_MIN, END_MAX = 7.5, 10.5                          # Cena 3 (ícone), em segundos

# =============================================================================
# 1. CONTEÚDO (conteudos/<id>.py) E LINHA DO TEMPO DA FALA
# =============================================================================
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _caminho_conteudo():
    p = os.environ.get("CRT_CONTEUDO")             # processos filhos do --workers
    if p:
        return p
    for a in sys.argv[1:]:
        if a.endswith(".py") and not a.startswith("-"):
            return a
    sys.exit("Uso: python engine/gerar_video_crt.py conteudos/<id>.py [--testar|--extras|--stills|--checar]")


CONTEUDO = os.path.abspath(_caminho_conteudo())
os.environ["CRT_CONTEUDO"] = CONTEUDO
_C = {}
with open(CONTEUDO, encoding="utf-8") as _f:
    exec(compile(_f.read(), CONTEUDO, "exec"), _C)

META = _C["META"]
ID = META["id"]
PROFILE = "crt_code"
FORMATO = META.get("formato", "quiz")
LETTERS = ["A", "B", "C", "D"]
SERIE_TAG = f"{META['serie']} #{META['numero']:02d}"

# Cabeçalho: série numerada (nunca "LeetCode" na tela), exemplo e título
HEADER = [
    (f"{SERIE_TAG} :: {META['dificuldade']} :: PYTHON", BRIGHT),
    ("=", DIM),                                         # régua: ocupa a largura toda
    (_C["EXEMPLO"], NORM),
    (META["titulo"], BRIGHT),
]
assert any("PAUSA" in lg for lg, _ in _C["ABERTURA"]), "a abertura precisa de uma legenda com PAUSA"
FALAS = [("abertura", lg, fl) for lg, fl in _C["ABERTURA"]]

if FORMATO == "quiz":
    # 2 falas por opção (1ª = o bug, durante o zoom; 2ª = o teste, termina no resultado)
    OPTIONS = _C["OPTIONS"]
    ORDEM = _C["ORDEM"]
    ETAPAS = list(ORDEM)
    assert sorted(ORDEM) == LETTERS, "ORDEM precisa ter A, B, C e D"
    assert [L for L in LETTERS if OPTIONS[L]["ok"]] == [ORDEM[-1]], "a correta (única) resolve por último"
    assert all(len(_C["RESOLUCAO"][L]) == 2 for L in LETTERS), "cada opção tem exatamente 2 falas"
elif FORMATO == "bug_hunt":
    # 1 código; etapas: teste (FALHOU) -> suspeitos -> o bug -> o conserto (PASSOU)
    OPTIONS, ORDEM = {}, []
    DEF = _C["DEF"]
    CODIGO = _C["CODIGO"]
    BUG = _C["BUG"]
    SUSPEITAS = _C["SUSPEITAS"]
    TESTE, TESTES_OK = _C["TESTE"], _C["TESTES_OK"]
    ETAPAS = ["teste"] + [f"s{i + 1}" for i in range(len(SUSPEITAS))] + ["bug", "fix"]
    _n = {"teste": 1, "bug": 2, "fix": 2}
    for _k in ETAPAS:
        assert len(_C["RESOLUCAO"][_k]) == _n.get(_k, 1), f"RESOLUCAO[{_k!r}] precisa de {_n.get(_k, 1)} fala(s)"
    assert 1 <= len(SUSPEITAS) <= 3, "de 1 a 3 suspeitos"
elif FORMATO == "saida_misteriosa":
    # programa curto + 4 saídas; etapas: passos do trace -> eliminação -> revela -> lição
    OPTIONS, ORDEM = {}, []
    CODIGO = _C["CODIGO"]
    OPCOES, CORRETA = _C["OPCOES"], _C["CORRETA"]
    PASSOS, ELIMINA, RODAR = _C["PASSOS"], _C["ELIMINA"], _C["RODAR"]
    LICAO = _C.get("LICAO")
    TRACE_CMD = _C.get("TRACE_CMD", "trace " + RODAR["cmd"].split()[-1])
    ETAPAS = [f"passo{i + 1}" for i in range(len(PASSOS))] + ["elimina", "revela"] + (["licao"] if LICAO else [])
    assert sorted(OPCOES) == LETTERS and CORRETA in LETTERS, "OPCOES precisa de A, B, C e D"
    assert sorted(ELIMINA + [CORRETA]) == LETTERS, "ELIMINA = as 3 letras erradas"
    assert 2 <= len(PASSOS) <= 4, "de 2 a 4 passos no trace"
    for _k in ETAPAS:
        assert len(_C["RESOLUCAO"][_k]) == 1, f"RESOLUCAO[{_k!r}] precisa de 1 fala"
elif FORMATO == "antes_depois":
    # versão lenta x rápida com tempos medidos nesta máquina; 4 faixas de "quantas vezes"
    OPTIONS, ORDEM = {}, []
    PREPARO, ANTES, DEPOIS = _C["PREPARO"], _C["ANTES"], _C["DEPOIS"]
    FOCO_ANTES, FOCO_DEPOIS = _C["FOCO_ANTES"], _C["FOCO_DEPOIS"]
    OPCOES, CORRETA = _C["OPCOES"], _C["CORRETA"]
    RODAR = _C.get("RODAR", "python busca.py")
    LICAO = _C.get("LICAO")
    MEDICAO_FALTA = "MEDICAO" not in _C
    MEDICAO = _C.get("MEDICAO") or dict(antes=1.0, depois=0.001)
    ETAPAS = ["antes", "depois", "placar"] + (["licao"] if LICAO else [])
    _n = {"antes": 2, "depois": 2}
    for _k in ETAPAS:
        assert len(_C["RESOLUCAO"][_k]) == _n.get(_k, 1), f"RESOLUCAO[{_k!r}] precisa de {_n.get(_k, 1)} fala(s)"
    assert sorted(OPCOES) == LETTERS and CORRETA in LETTERS, "OPCOES precisa de A, B, C e D"
    RAZAO = MEDICAO["antes"] / MEDICAO["depois"]
else:
    sys.exit(f"formato ainda não suportado pelo motor: {FORMATO}")
for _k in ETAPAS:
    FALAS += [(_k, lg, fl) for lg, fl in _C["RESOLUCAO"][_k]]

SEG_POR_PALAVRA = 0.345     # ritmo medido da Aoede no AI Studio (~2,9 palavras/s)
RES_LEAD = 0.40             # o resultado cai ~0,4 s antes do fim da fala (a última palavra)


def dur_fala(fala):
    return (SEG_POR_PALAVRA * len(fala.split()) + 0.28 * fala.count("...")
            + 0.10 * sum(fala.count(c) for c in ",:;"))


def estimar_tempos():
    """Tempo (início, fim) de cada fala antes de existir o WAV."""
    out = []
    for k, (kind, _, fl) in enumerate(FALAS):
        if k == 0:
            t = POWER_T
        else:
            pk = FALAS[k - 1][0]
            pa, pb = out[-1]
            if kind == pk:
                t = pb + (0.30 if kind == "abertura" else 0.20)
            elif pk == "abertura":
                t = max(pb + 0.45, pa + 4.0) + 0.30       # contagem regressiva
            else:
                t = pb + 0.60                             # respiro entre blocos
        out.append((round(t, 2), round(t + dur_fala(fl), 2)))
    return out


ESTIMADO = "TEMPOS" not in _C
TEMPOS = estimar_tempos() if ESTIMADO else [tuple(x) for x in _C["TEMPOS"]]
assert len(TEMPOS) == len(FALAS), f"TEMPOS tem {len(TEMPOS)} itens; FALAS tem {len(FALAS)}"

# Derivados: início de cada bloco, instantes dos resultados, Cena 3 e legendas
_first = {}
for _k, (_kind, _, _) in enumerate(FALAS):
    if _kind != "abertura" and _kind not in _first:
        _first[_kind] = _k
BLOCOS_T = [(_k, round(TEMPOS[_first[_k]][0] - 0.30, 3)) for _k in ETAPAS]
# fala cuja última palavra é o resultado (FALHOU/PASSOU)
if FORMATO == "quiz":
    RES_FALAS = {L: _first[L] + 1 for L in ORDEM}
    FINAL_RES = ORDEM[-1]
elif FORMATO == "bug_hunt":
    RES_FALAS = {"teste": _first["teste"], "fix": _first["fix"] + 1}
    FINAL_RES = "fix"
elif FORMATO == "saida_misteriosa":
    RES_FALAS = {"revela": _first["revela"]}
    FINAL_RES = "revela"
else:
    # o cronômetro para na última palavra de cada 2ª fala; o placar acende a faixa certa
    RES_FALAS = {"antes": _first["antes"] + 1, "depois": _first["depois"] + 1, "placar": _first["placar"]}
    FINAL_RES = "placar"
RES = {k: _C.get("RES_T", {}).get(k, round(TEMPOS[i][1] - RES_LEAD, 3)) for k, i in RES_FALAS.items()}
RESOLVE = BLOCOS_T if FORMATO == "quiz" else []
for _L in ORDEM:
    OPTIONS[_L]["res_t"] = RES[_L]
# a Cena 3 espera o PASSOU respirar (pulso de bloom + acorde, ~0,9 s)
SCENE3_T = round(max(TEMPOS[-1][1] + 0.25, RES[FINAL_RES] + 0.9), 3)
SUBS = [(TEMPOS[i][0], TEMPOS[i + 1][0] if i + 1 < len(FALAS) else SCENE3_T, FALAS[i][1], TEMPOS[i][1])
        for i in range(len(FALAS))]

DUR = math.ceil(max(DUR_MIN + 0.5, SCENE3_T + END_MIN) * FPS) / FPS
NFR = int(round(FPS * DUR))
DURACAO_ERRO = None
if DUR > DUR_MAX:
    DURACAO_ERRO = f"fala longa demais: a Cena 3 começa em {SCENE3_T:.1f} s e o vídeo teria {DUR:.1f} s (máx. {DUR_MAX})"
elif DUR - SCENE3_T > END_MAX:
    DURACAO_ERRO = f"fala curta demais: a Cena 3 começa em {SCENE3_T:.1f} s (mín. {DUR_MIN + 0.5 - END_MAX:.1f} s)"

# Narração: trechos do WAV (início, fim no arquivo) -> início no vídeo
NARRACAO = _C.get("NARRACAO", [])
NARRACAO_PADRAO = os.path.join(RAIZ, _C.get("NARRACAO_ARQUIVO", os.path.join("entrada", ID + ".wav")))
SAIDA = os.path.join(RAIZ, "saida", ID)
CTA_FIM = _C.get("CTA_FIM", f"> SEGUE PRO {META['serie']} #{META['numero'] + 1:02d}")


# =============================================================================
# 2. FONTE (VT323, OFL) COM FALLBACK
# =============================================================================
VT323_URLS = [
    "https://raw.githubusercontent.com/google/fonts/main/ofl/vt323/VT323-Regular.ttf",
    "https://github.com/google/fonts/raw/main/ofl/vt323/VT323-Regular.ttf",
]
FALLBACK_FONTS = [
    "DejaVuSansMono.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf",
    "/System/Library/Fonts/Menlo.ttc", "/Library/Fonts/Courier New.ttf",
    "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
]


def find_font():
    here = os.path.dirname(os.path.abspath(__file__))
    local = os.path.join(here, "VT323-Regular.ttf")
    if os.path.exists(local):
        return local
    for url in VT323_URLS:
        try:
            print("Baixando VT323 ...")
            with urllib.request.urlopen(url, timeout=20) as r:
                data = r.read()
            if len(data) > 10000:
                with open(local, "wb") as f:
                    f.write(data)
                return local
        except Exception as e:  # sem internet: usa fallback
            print("  falhou:", e)
    for p in FALLBACK_FONTS:
        try:
            ImageFont.truetype(p, 20)
            print("Usando fonte de fallback:", p)
            return p
        except Exception:
            pass
    sys.exit("Nenhuma fonte monoespaçada encontrada. Coloque VT323-Regular.ttf ao lado do script.")


class Grid:
    """Uma grade de caracteres: célula cw x ch (proporção 1:2, como no STYLE)."""

    def __init__(self, font_path, cw, x0, y0, ch=None):
        self.cw, self.ch = cw, ch if ch else 2 * cw
        probe = ImageFont.truetype(font_path, 100)
        adv = probe.getlength("M") / 100.0
        self.font = ImageFont.truetype(font_path, max(8, int(round(cw / adv))))
        top, bot = self.font.getbbox("M")[1], self.font.getbbox("M")[3]
        self.dy = self.ch / 2.0 - (top + bot) / 2.0      # centra as maiúsculas na célula
        self.x0, self.y0 = x0, y0

    def x(self, col):
        return self.x0 + col * self.cw

    def y(self, row):
        return self.y0 + row * self.ch


# =============================================================================
# 3. LINHA DO TEMPO (tudo pré-calculado, compartilhado entre vídeo e áudio)
# =============================================================================
class Typed:
    """Texto digitado: tempo de aparição de cada caractere."""

    def __init__(self, text, times):
        self.text, self.times = text, list(times)

    def n(self, t):
        return bisect_right(self.times, t)

    @property
    def end(self):
        return self.times[-1] if self.times else 0.0


def machine(text, t0, dt):
    return Typed(text, [t0 + i * dt for i in range(len(text))])


def human(text, t0, rng, mean=0.055):
    times, t = [], t0
    for ch in text:
        times.append(t)
        d = rng.gamma(4.0, mean / 4.0)
        if ch in " (,[":
            d += rng.uniform(0.02, 0.07)
        if rng.random() < 0.08:
            d += rng.uniform(0.08, 0.18)                 # pequena hesitação
        t += d
    return Typed(text, times)


def make_icon(cw, ch, width=624.0):
    """Ícone de usuário com proporção real (cabeça redonda + ombros), amostrado
    na grade de células cw x ch (1:2). Preenchido com os bits ASCII de PROFILE."""
    R = 0.24 * width                     # raio da cabeça (diâmetro ~ metade da largura)
    gap = 0.07 * width                   # pescoço
    body_h = 0.40 * width
    body_top = 2 * R + gap
    total_h = body_top + body_h
    ncol = int(round(width / cw))
    nrow = int(round(total_h / ch))
    bits = "".join(f"{ord(c):08b}" for c in PROFILE)
    S = 4
    cells, k = [], 0
    for r in range(nrow):
        for c in range(ncol):
            cov = 0
            for sy in range(S):
                for sx in range(S):
                    x = (c + (sx + 0.5) / S) * cw - width / 2
                    y = (r + (sy + 0.5) / S) * ch
                    head = x * x + (y - R) ** 2 <= R * R
                    body = False
                    if body_top <= y <= total_h:
                        u = abs(x) / (width / 2)
                        v = (total_h - y) / body_h
                        body = u ** 2.6 + v ** 2.6 <= 1.0       # ombros arredondados
                    cov += head or body
            if cov / (S * S) >= 0.45:
                cells.append((r, c, bits[k % len(bits)]))
                k += 1
    return cells, ncol, nrow


LOG_TXT0 = 10                                        # "[ LOG ] > " ocupa 10 colunas
GUT = 3                                              # bug hunt: número da linha na margem (" 1 ")
GUT_S = 2                                            # saída misteriosa: ponteiro de execução ("> ")
GAPS = dict(hdr=1.5, opt=1.0, prompt=1.2, log=1.2)   # pesos das folgas verticais


def fmt_t(s):
    """Tempo medido, curto e legível: 3.21 s | 412 ms | 2.14 ms | 0.031 ms."""
    if s >= 1:
        return f"{s:.2f} s"
    if s >= 0.1:
        return f"{s * 1000:.0f} ms"
    if s >= 0.001:
        return f"{s * 1000:.2f} ms"
    return f"{s * 1000:.3f} ms"


def fmt_cron(s):
    return f"{s:7.3f} s"


def turbo_linhas():
    """Antes e depois: as linhas do bloco de código, com o tipo de cada uma."""
    out = [("prep", l) for l in PREPARO] + [("vazio", "")]
    out += [("titulo", "ANTES")] + [("antes", "  " + l) for l in ANTES] + [("vazio", "")]
    out += [("titulo", "DEPOIS")] + [("depois", "  " + l) for l in DEPOIS]
    return out


def compute_layout():
    """Escolhe o maior tamanho de célula que cabe na safe zone (largura e altura)."""
    W_av, H_av = SAFE_X1 - SAFE_X0, SAFE_Y1 - SAFE_Y0
    if FORMATO == "bug_hunt":
        consoles = [TESTE, BUG, TESTES_OK]
        need_cols = max(
            max(len(l) for l in CODIGO + [BUG["correcao"]]) + GUT,
            max(len(t) for t, _ in HEADER if set(t) != {"="}),
            len(DEF) + 6 + len("[ PASSOU ]"),
            max(max(len(c.get("cmd", "")), len(c.get("res", ""))) + 2 for c in consoles),
            max([len(l) + 2 for c in consoles for fr in c.get("trace", []) for l in fr] or [0]),
            40)
        rows = len(HEADER) + 1 + len(CODIGO) + PROMPT_ROWS + 3
        W_ef = W_av - 16                      # o glifo do VT323 passa um pouco da célula
        cw = min(W_ef / need_cols, H_av / (2 * (rows + 1.7)), 22.0)
        return dict(cw=cw, ch=2 * cw, cols=int(W_ef / cw + 1e-6))
    if FORMATO == "saida_misteriosa":
        vars_ = [l for p in PASSOS for l in p["vars"]]
        con = ["> " + TRACE_CMD, "> " + RODAR["cmd"], "-> " + OPCOES[CORRETA]] + \
              (["> " + LICAO["correcao"], "-> " + LICAO["saida"]] if LICAO else [])
        need_cols = max(
            max(len(l) for l in CODIGO) + GUT_S,
            max(len(o) for o in OPCOES.values()) + 3,
            max(len(t) for t, _ in HEADER if set(t) != {"="}),
            max(len(l) for l in con),
            max([len(l) + 2 for l in vars_] or [0]),
            40)
        rows = len(HEADER) + len(CODIGO) + 4 + PROMPT_ROWS + 3
        W_ef = W_av - 16
        cw = min(W_ef / need_cols, H_av / (2 * (rows + 1.7)), 22.0)
        return dict(cw=cw, ch=2 * cw, cols=int(W_ef / cw + 1e-6))
    if FORMATO == "antes_depois":
        con = ["> " + RODAR + " depois", "tempo " + fmt_cron(999.999) + "  (x99 acelerado)",
               "-> " + fmt_t(9.999), "ANTES   " + fmt_t(9.999), "-> 99999x MAIS RÁPIDO"] + \
              (["> " + LICAO] if LICAO else [])
        need_cols = max(
            max(len(l) for _, l in turbo_linhas()),
            len("DEPOIS ") + 6 + len("[ 999.9 ms ]"),
            max(len(o[2]) for o in OPCOES.values()) + 3,
            max(len(t) for t, _ in HEADER if set(t) != {"="}),
            max(len(l) for l in con),
            40)
        rows = len(HEADER) + len(turbo_linhas()) + 4 + PROMPT_ROWS + 3
        W_ef = W_av - 16
        cw = min(W_ef / need_cols, H_av / (2 * (rows + 1.7)), 22.0)
        return dict(cw=cw, ch=2 * cw, cols=int(W_ef / cw + 1e-6))
    need_cols = max(
        max(len(l) for o in OPTIONS.values() for l in o["code"]) + 2,
        max(len(t) for t, _ in HEADER if set(t) != {"="}),
        max(max(len(o["cmd"]), len(o["res"])) + 2 for o in OPTIONS.values()),
        max([len(l) + 2 for o in OPTIONS.values() for fr in o.get("trace", []) for l in fr] or [0]),
        len("OPÇÃO A ") + 6 + len("[ PASSOU ]"),
        40)
    rows = len(HEADER) + sum(1 + len(o["code"]) for o in OPTIONS.values()) + PROMPT_ROWS + 3
    min_gap_rows = 0.6 + 0.45 * (len(OPTIONS) - 1) + 0.5 + 0.6
    cw = min(W_av / need_cols, H_av / (2 * (rows + min_gap_rows)), 22.0)
    return dict(cw=cw, ch=2 * cw, cols=int(W_av // cw))


def build_timeline(cols_code):
    rng = np.random.default_rng(7)
    tl = {}
    # --- cabeçalho
    # A abertura nasce com a câmera perto: a série é digitada grande enquanto o gancho
    # é falado, a câmera desce para o título (digitação dramática) e depois abre.
    hdr, t = [], POWER_T
    for i, (text, lvl) in enumerate(HEADER):
        if set(text) == {"="}:
            text = "=" * cols_code
        sp = machine(text, t, HDR_DT[i])
        hdr.append((sp, lvl))
        t = sp.end + 0.05
    tl["header"] = hdr
    {"bug_hunt": corpo_bug, "saida_misteriosa": corpo_saida,
     "antes_depois": corpo_turbo}.get(FORMATO, corpo_quiz)(tl, cols_code, rng)
    # contagem regressiva do "pausa e escolhe" (legenda da Cena 1 que fala em PAUSA)
    t_res0 = BLOCOS_T[0][1]
    pa = [sb[0] for sb in SUBS if "PAUSA" in sb[2] and sb[0] < t_res0]
    tl["count"] = (pa[0] if pa else t_res0 - 3.5, t_res0)
    # --- LOG: palavra por palavra
    logs = []
    for (a, b, text, fala_fim) in SUBS:
        words = text.split(" ")
        total = sum(len(w) + 1 for w in words)
        speech = max(0.3, fala_fim - a - 0.15)
        cum, wt = 0, []
        for w in words:
            wt.append(a + speech * cum / total)
            cum += len(w) + 1
        lines = wrap_log(text)
        # tempos por caractere (cada palavra digitada rapidamente a partir do seu tempo)
        char_times = []
        wi = 0
        for li, line in enumerate(lines):
            ct = []
            for w_idx, w in enumerate(line.split(" ")):
                tw = wt[wi]
                wi += 1
                if w_idx > 0:
                    ct.append(tw)                         # o espaço
                ct += [tw + 0.012 * j for j in range(len(w))]
            char_times.append(Typed(line, ct))
        logs.append(dict(a=a, b=b, lines=char_times))
    tl["logs"] = logs
    # --- end card
    cells = make_icon(ICON_CW, 2 * ICON_CW)[0]
    t0, t1 = SCENE3_T + 0.4, SCENE3_T + 4.1
    tl["icon"] = [(r, c, ch, t0 + (t1 - t0) * i / len(cells)) for i, (r, c, ch) in enumerate(cells)]
    tl["name"] = human(PROFILE, SCENE3_T + NAME_DELAY, rng, 0.09)
    tl["cta"] = human(CTA_FIM, tl["name"].end + CTA_DELAY, rng, 0.06)
    return tl


def corpo_quiz(tl, cols_code, rng):
    hdr = tl["header"]
    # --- opções (título digitado + pontos + código)
    t = hdr[-1][0].end + 0.18
    opts = {}
    for L in LETTERS:
        o = OPTIONS[L]
        title = title_line(L, "[ ? ]", cols_code)
        times = [t + i * 0.022 for i in range(9)]
        times += [times[-1] + 0.003 * (i + 1) for i in range(len(title) - 9)]
        tsp = Typed(title, times)
        t = tsp.end + 0.04
        code = []
        for line in o["code"]:
            sp = machine("  " + line, t, 0.0052)
            code.append(sp)
            t = sp.end + 0.03
        opts[L] = dict(title=tsp, code=code)
        t += 0.12
    tl["opts"] = opts
    tl["prompt_t"] = t + 0.1
    # --- blocos da resolução
    # Cada bloco: 1ª legenda = câmera aproxima no bug; 2ª legenda = câmera volta,
    # o comando é digitado, o trace roda e o status muda no res_t.
    blocks = []
    E = CAM_EASE
    for k, (L, T) in enumerate(RESOLVE):
        o = OPTIONS[L]
        end = RESOLVE[k + 1][1] if k + 1 < len(RESOLVE) else SCENE3_T
        subs_b = [sb for sb in SUBS if T - 0.3 <= sb[0] < end - 0.3]
        trace = o.get("trace", [])
        run_need = 0.35 + 0.32 * max(1, len(trace))
        latest_cmd_end = o["res_t"] - run_need
        fast = len(o["cmd"]) * 0.022
        zin = T + 0.35
        zout = subs_b[1][0] if len(subs_b) > 1 else T + 4.0
        zout = min(zout, latest_cmd_end - fast - 0.3)
        foc = list(o.get("focus", []))
        if zout - zin < 2 * E + 0.7 * len(foc):
            foc = foc[:1]                                 # pouco tempo: um alvo só
        if zout - zin < 2 * E + 0.6:
            foc = []
        c0 = zout + 0.3 if foc else T + 0.5
        cmd = human(o["cmd"], c0, rng, 0.05)
        if cmd.end > latest_cmd_end:                      # sem tempo: digitação de máquina
            dt = max(0.018, (latest_cmd_end - c0) / max(1, len(o["cmd"])))
            cmd = machine(o["cmd"], c0, dt)
        run0 = cmd.end + 0.12
        span = max(0.2, o["res_t"] - 0.2 - run0 - 0.08)
        tr_t = [run0 + 0.08 + span * j / max(1, len(trace)) for j in range(len(trace))]
        blocks.append(dict(L=L, T=T, end=end, cmd=cmd, run0=run0, res_t=o["res_t"], ok=o["ok"],
                           zin=zin, zout=zout, focus=foc, trace=trace, tr_t=tr_t))
    tl["blocks"] = blocks


def _cmd_tempo(texto, c0, latest, rng):
    """Comando digitado à mão; se não couber até `latest`, vira digitação de máquina."""
    cmd = human(texto, c0, rng, 0.05)
    if cmd.end > latest:
        cmd = machine(texto, c0, max(0.018, (latest - c0) / max(1, len(texto))))
    return cmd


def corpo_bug(tl, cols_code, rng):
    """Bug hunt: 1 código com linhas numeradas. Etapas:
    teste (roda e FALHA) -> s1..sN (suspeitos inocentados) -> bug (zoom + trace)
    -> fix (a linha é apagada e redigitada; os testes rodam; PASSOU)."""
    hdr = tl["header"]
    t = hdr[-1][0].end + 0.18
    st = status_line("[ ? ]", cols_code)
    times = [t + i * 0.022 for i in range(len(DEF))]
    times += [times[-1] + 0.003 * (i + 1) for i in range(len(st) - len(DEF))]
    tsp = Typed(st, times)
    t = tsp.end + 0.05
    code = []
    for line in CODIGO:
        sp = machine(line, t, 0.009)
        code.append(sp)
        t = sp.end + 0.04
    tl["code"] = dict(title=tsp, code=code)
    tl["prompt_t"] = t + 0.1
    E = CAM_EASE
    blocks = []
    for idx, (k, T) in enumerate(BLOCOS_T):
        end = BLOCOS_T[idx + 1][1] if idx + 1 < len(BLOCOS_T) else SCENE3_T
        i0 = _first[k]
        b = dict(L=k, T=T, end=end, focus=[], trace=[], tr_t=[], cmd=None, res_t=None, ok=None,
                 efeito=None, sweep=True, zin=T + 0.35, zout=T + 0.35,
                 zmin=CAM_ZMIN_BUG)    # a linha inteira (com a margem) cabe no quadro
        if k == "teste":
            trace = TESTE.get("trace", [])
            res_t = RES["teste"]
            latest = res_t - (0.35 + 0.32 * max(1, len(trace)))
            cmd = _cmd_tempo(TESTE["cmd"], T + 0.5, latest, rng)
            b.update(cmd=cmd, res=TESTE["res"], res_t=res_t, efeito="falhou", ok=False, trace=trace)
        elif k.startswith("s"):
            li, tok = SUSPEITAS[int(k[1:]) - 1]
            zout = min(TEMPOS[i0][1] + 0.05, end - E - 0.05)
            b.update(focus=[(li - 1, tok)], zout=zout, clear_t=zout, sweep=False)
        elif k == "bug":
            zout = TEMPOS[i0 + 1][0]
            cmd = machine(BUG["cmd"], zout + 0.3, 0.022)
            b.update(focus=[(BUG["linha"] - 1, BUG["trecho"])], zout=zout, cmd=cmd,
                     trace=BUG.get("trace", []), trace_fim=TEMPOS[i0 + 1][1] - 0.15)
        elif k == "fix":
            zout = TEMPOS[i0 + 1][0]
            li = BUG["linha"] - 1
            old, new = CODIGO[li], BUG["correcao"]
            p = 0
            while p < min(len(old), len(new)) and old[p] == new[p]:
                p += 1
            e0 = b["zin"] + E + 0.15
            erase = [e0 + j * 0.035 for j in range(len(old) - p)]
            ty0 = (erase[-1] if erase else e0) + 0.18
            typed = human(new[p:], ty0, rng, 0.065)
            if typed.end > zout - 0.25:
                typed = machine(new[p:], ty0, max(0.02, (zout - 0.25 - ty0) / max(1, len(new) - p)))
            trace = TESTES_OK.get("trace", [])
            res_t = RES["fix"]
            latest = res_t - (0.35 + 0.32 * max(1, len(trace)))
            cmd = _cmd_tempo(TESTES_OK["cmd"], zout + 0.3, latest, rng)
            b.update(focus=[(li, new.strip())], zout=zout, cmd=cmd, res=TESTES_OK["res"], res_t=res_t,
                     efeito="passou", ok=True, trace=trace,
                     edit=dict(p=p, old=old, new=new, erase=erase, typed=typed))
        # trace: quadros entre o Enter e o resultado (ou o fim da fala, no bug)
        if b["cmd"] is not None:
            b["run0"] = b["cmd"].end + 0.12
            t_fim = b["res_t"] - 0.2 if b["res_t"] is not None else b["trace_fim"]
            span = max(0.2, t_fim - b["run0"] - 0.08)
            n = max(1, len(b["trace"]))
            b["tr_t"] = [b["run0"] + 0.08 + span * j / n for j in range(len(b["trace"]))]
        blocks.append(b)
    tl["blocks"] = blocks


def corpo_saida(tl, cols_code, rng):
    """Saída misteriosa: o programa e as 4 saídas possíveis. Etapas:
    passo1..N (ponteiro + zoom na linha + variáveis no console) -> elimina (as 3
    erradas riscadas) -> revela (roda de verdade; a saída real acende a correta: PASSOU)
    -> licao (a linha corrigida e a saída nova)."""
    hdr = tl["header"]
    t = hdr[-1][0].end + 0.18
    code = []
    for line in CODIGO:
        sp = machine(line, t, 0.010)
        code.append(sp)
        t = sp.end + 0.05
    t += 0.15
    opts = {}
    for L in LETTERS:
        s = f"{L}  {OPCOES[L]}"
        times = [t + i * 0.03 for i in range(3)] + [t + 0.09 + i * 0.006 for i in range(len(s) - 3)]
        opts[L] = Typed(s, times)
        t = opts[L].end + 0.08
    tl["code"], tl["opts"] = code, opts
    tl["prompt_t"] = t + 0.1
    E = CAM_EASE
    blocks = []
    for idx, (k, T) in enumerate(BLOCOS_T):
        end = BLOCOS_T[idx + 1][1] if idx + 1 < len(BLOCOS_T) else SCENE3_T
        i0 = _first[k]
        a, bb = TEMPOS[i0]
        b = dict(L=k, T=T, end=end, focus=[], trace=[], tr_t=[], cmd=None, res_t=None, ok=None,
                 efeito=None, sweep=False, zin=T + 0.35, zout=T + 0.35, zmin=CAM_ZMIN_BUG, extra_stills=[])
        if k.startswith("passo"):
            n = int(k[5:])
            p = PASSOS[n - 1]
            zout = min(bb + 0.05, end - E - 0.05)
            t_v = b["zin"] + E + 0.05
            v1 = machine(p["vars"][0], t_v, 0.016)
            v2 = machine(p["vars"][1], v1.end + 0.06, 0.016)
            # zoom contido: a linha e as variáveis (inteiras) cabem juntas no quadro
            larg = max(len(v) for v in p["vars"]) + 3
            zmax = max(1.0, min(1.5, (SAFE_X1 - SAFE_X0) / (larg * LAYOUT["cw"])))
            b.update(focus=[(p["linha"] - 1, p["trecho"])], zout=zout, vars=(v1, v2), sweep=n == 1,
                     zmax=zmax, zmin=min(CAM_ZMIN_BUG, zmax))
            if n == 1:
                b["cmd"] = machine(TRACE_CMD, T + 0.3, 0.02)
        elif k == "elimina":
            nE = len(ELIMINA)
            b["strikes"] = {L: a + (bb - a) * (j + 0.8) / (nE + 0.3) for j, L in enumerate(ELIMINA)}
            b["extra_stills"] = [b["strikes"][ELIMINA[-1]] + 0.1]
        elif k == "revela":
            res_t = RES["revela"]
            cmd = _cmd_tempo(RODAR["cmd"], T + 0.4, res_t - 1.0, rng)
            out = machine(OPCOES[CORRETA], cmd.end + 0.25, 0.012)
            b.update(cmd=cmd, out=out, res_t=res_t, efeito="passou", ok=True, sweep=True)
            b["run0"] = cmd.end + 0.12
            b["extra_stills"] = [(out.end + res_t) / 2]
        elif k == "licao":
            c0 = T + 0.4
            cmd = _cmd_tempo(LICAO["correcao"], c0, max(c0 + 0.6, bb - 0.9), rng)
            out = machine("-> " + LICAO["saida"], cmd.end + 0.3, 0.012)
            b.update(cmd=cmd, out=out)
            b["extra_stills"] = [out.end + 0.3]
        blocks.append(b)
    tl["blocks"] = blocks


def linha_turbo(kind, n):
    """Índice (na lista de turbo_linhas) da n-ésima linha (1-based) do tipo dado."""
    return [i for i, (k, _) in enumerate(turbo_linhas()) if k == kind][n - 1]


def titulo_turbo(nome, status, cols):
    return nome + " " + "." * (cols - len(nome) - 2 - len(status)) + " " + status


def corpo_turbo(tl, cols_code, rng):
    """Antes e depois: preparo + versão lenta + versão rápida e 4 faixas de "quantas vezes
    mais rápido". Etapas: antes (zoom; roda com cronômetro em tempo real) -> depois (zoom;
    roda) -> placar (a razão medida acende a faixa certa: PASSOU) -> lição."""
    hdr = tl["header"]
    t = hdr[-1][0].end + 0.18
    linhas = []
    for kind, s in turbo_linhas():
        if kind == "vazio":
            linhas.append((kind, Typed("", [])))
            continue
        if kind == "titulo":
            st = titulo_turbo(s, "[ ? ]", cols_code)
            times = [t + i * 0.03 for i in range(len(s))]
            times += [times[-1] + 0.003 * (i + 1) for i in range(len(st) - len(s))]
            sp = Typed(st, times)
        else:
            sp = machine(s, t, 0.009)
        linhas.append((kind, sp))
        t = sp.end + 0.05
    t += 0.15
    opts = {}
    for L in LETTERS:
        s = f"{L}  {OPCOES[L][2]}"
        times = [t + i * 0.03 for i in range(3)] + [t + 0.09 + i * 0.008 for i in range(len(s) - 3)]
        opts[L] = Typed(s, times)
        t = opts[L].end + 0.08
    tl["code"], tl["opts"] = linhas, opts
    tl["prompt_t"] = t + 0.1
    blocks = []
    for idx, (k, T) in enumerate(BLOCOS_T):
        end = BLOCOS_T[idx + 1][1] if idx + 1 < len(BLOCOS_T) else SCENE3_T
        i0 = _first[k]
        b = dict(L=k, T=T, end=end, focus=[], trace=[], tr_t=[], cmd=None, res_t=None, ok=None,
                 efeito=None, sweep=True, zin=T + 0.35, zout=T + 0.35, zmin=CAM_ZMIN_BUG, extra_stills=[])
        if k in ("antes", "depois"):
            n, trecho = FOCO_ANTES if k == "antes" else FOCO_DEPOIS
            zout = TEMPOS[i0 + 1][0]
            run_end = RES[k]
            t_real = MEDICAO[k]
            texto = f"{RODAR} {k}"
            c0 = zout + 0.3
            if k == "depois":                     # instantâneo: digita perto do fim da fala
                c0 = max(c0, run_end - 0.45 - len(texto) * 0.06)
            cmd = _cmd_tempo(texto, c0, run_end - 0.3, rng)
            start = cmd.end + 0.15
            avail = max(0.05, run_end - start)
            if t_real <= avail:                   # cronômetro em tempo real
                run0, kfac = run_end - t_real, 1.0
            else:                                 # não cabe na fala: acelerado (e avisado na tela)
                run0, kfac = start, t_real / avail
            b.update(focus=[(linha_turbo(k, n), trecho)], zout=zout, cmd=cmd, run0=run0,
                     run_end=run_end, kfac=kfac, t_real=t_real)
            b["extra_stills"] = [(run0 + run_end) / 2, run_end + 0.12]
        elif k == "placar":
            res_t = RES["placar"]
            l1 = machine(f"ANTES   {fmt_t(MEDICAO['antes'])}", T + 0.3, 0.02)
            l2 = machine(f"DEPOIS  {fmt_t(MEDICAO['depois'])}", l1.end + 0.1, 0.02)
            fx = machine(f"-> {RAZAO:.0f}x MAIS RÁPIDO", max(l2.end + 0.2, res_t - 0.9), 0.02)
            b.update(placar=(l1, l2, fx), res_t=res_t, efeito="passou", ok=True, run0=T + 0.3)
        elif k == "licao":
            fim = TEMPOS[i0][1]
            cmd = _cmd_tempo(LICAO, T + 0.4, max(T + 1.0, fim - 0.5), rng)
            b.update(cmd=cmd, sweep=False)
            b["extra_stills"] = [cmd.end + 0.3]
        blocks.append(b)
    tl["blocks"] = blocks


def status_line(status, cols):
    """Bug hunt: a assinatura da função faz o papel do título, com o status no fim."""
    dots = cols - len(DEF) - 2 - len(status)
    return DEF + " " + "." * dots + " " + status


def title_line(L, status, cols):
    head = f"OPÇÃO {L} "
    dots = cols - len(head) - 1 - len(status)
    return head + "." * dots + " " + status


# ---- Dinâmica da Cena 2 ----
CAM_EASE = 0.45          # duração de cada movimento de câmera (push-in, pan, pull-out)
CAM_ZMIN, CAM_ZMAX = 1.45, 2.10   # faixa de zoom do push-in (tamanho da grade)
CAM_ZMIN_BUG = 1.20      # bug hunt: aceita zoom menor para mostrar a linha inteira com a margem
PROMPT_ROWS = 4          # console: comando, 2 linhas de trace, resultado
GLITCH_DUR = 0.30        # caracteres corrompidos na opção que acabou de falhar
JOLT_DUR, JOLT_PX = 0.35, 6.0      # tremida horizontal do CRT no FALHOU
SWEEP_DUR = 0.28         # varredura do feixe nas trocas de bloco e no PASSOU
SURGE_DUR = 0.9          # pulso de bloom no PASSOU

HDR_DT = (0.030, 0.004, 0.014, 0.040)   # s por caractere em cada linha do cabeçalho
INTRO_OUT = 0.60         # duração do pull-out da abertura
CTA_DELAY = 0.9          # pausa entre o nome e a chamada final
ICON_CW = 13.0
# ---- Cena 3: o último frame se reorganiza no ícone (momento de transformação) ----
MORPH_HOLD = 0.35        # tela congelada; tags inversas descarregam, pontilhados apagam
MORPH_SPREAD = 1.40      # janela em que as letras vão decolando (ordem de leitura)
MORPH_FLIGHT = 1.10      # duração do voo de cada letra
MORPH_ARC = 70.0         # curvatura máxima do caminho (px)
ICON_BINARY = True       # depois de formado, uma onda converte as letras nos bits de PROFILE
FLIP_T0, FLIP_DUR = SCENE3_T + 2.95, 0.70
NAME_DELAY = 3.80        # nome digitado após o ícone (s depois de SCENE3_T)
LAYOUT = compute_layout()
LOG_COLS = LAYOUT["cols"]
LOG_CAP = LOG_COLS - LOG_TXT0


def wrap_log(text):
    lines, cur = [], ""
    for w in text.split(" "):
        if cur and len(cur) + 1 + len(w) > LOG_CAP:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    lines.append(cur)
    assert len(lines) <= 2, f"Legenda LOG longa demais (>2 linhas): {text}"
    return lines


# =============================================================================
# 4. DESENHO DA GRADE (luminância)
# =============================================================================
GLITCH_CHARS = "#%@/\\|*+?$&"


def glitch(s, seed, frac=0.22):
    r = np.random.default_rng(seed)
    out = list(s)
    for i, c in enumerate(out):
        if c != " " and r.random() < frac:
            out[i] = GLITCH_CHARS[r.integers(0, len(GLITCH_CHARS))]
    return "".join(out)


def blink(t, period=1.06):
    return (t % period) < period * 0.5


class Scene:
    def __init__(self, font_path):
        # Uma grade só (mesmo cw para cabeçalho, código e LOG), dimensionada para
        # preencher a safe zone. Cabeçalho no topo, LOG colado no limite de baixo,
        # opções e prompt distribuídos no meio com as folgas proporcionais.
        cw, ch = LAYOUT["cw"], LAYOUT["ch"]
        self.cols = self.cols_code = LAYOUT["cols"]
        pad = 10                                       # folga para acentos (Á, Ç) no topo
        self.g_hdr = Grid(font_path, cw, SAFE_X0, SAFE_Y0 + pad)
        self.g_code = Grid(font_path, cw, SAFE_X0, 0)
        log_y = SAFE_Y1 - 3 * ch - 6                    # folga para descendentes (Ç, vírgula)
        self.g_log = Grid(font_path, cw, SAFE_X0, log_y)
        self.layout(SAFE_Y0 + pad + len(HEADER) * ch, log_y, ch)
        self.capture = None
        self.capture_rects = []
        self.font_path = font_path
        self.tl = build_timeline(self.cols)
        self.cam = None
        self.zfonts = {}
        self.build_camera()
        self.build_morph()

    def layout(self, top, log_y, ch):
        opt_rows = [1 + len(OPTIONS[L]["code"]) for L in LETTERS]
        used = (sum(opt_rows) + PROMPT_ROWS) * ch
        wsum = GAPS["hdr"] + GAPS["opt"] * (len(LETTERS) - 1) + GAPS["prompt"] + GAPS["log"]
        unit = max(0.0, (log_y - top) - used) / wsum
        y = top + GAPS["hdr"] * unit
        self.opt_y = {}
        for k, L in enumerate(LETTERS):
            self.opt_y[L] = y
            y += opt_rows[k] * ch + (GAPS["opt"] * unit if k < len(LETTERS) - 1 else 0)
        self.prompt_y = y + GAPS["prompt"] * unit

    def alvo(self, b, li, tok):
        """Alvo da câmera: (centro y da linha, coluna onde o trecho começa)."""
        line = OPTIONS[b["L"]]["code"][li]
        pos = line.find(tok)
        assert pos >= 0, f"trecho de focus não encontrado: {tok!r} em {line!r}"
        return self.opt_y[b["L"]] + (li + 1) * LAYOUT["ch"] + LAYOUT["ch"] / 2, 2 + pos, pos

    # ---------- Cena 3: transformação do último frame no ícone
    def build_morph(self):
        # 1) captura todos os caracteres do último frame da Cena 2
        self.capture, self.capture_rects = [], []
        self.draw(SCENE3_T - 1e-3, _img=Image.new("L", (8, 8)))
        glyphs, self.capture = self.capture, None
        real = sorted([g for g in glyphs if not g["filler"]], key=lambda g: (round(g["y"]), g["x"]))
        self.morph_filler = [g for g in glyphs if g["filler"]]
        # 2) escolhe o tamanho de célula do ícone para usar ~todas as letras
        cands = []
        for k in range(0, 25):
            cw = 16.0 - 0.25 * k                    # 16 .. 10
            cands.append((cw,) + make_icon(cw, 2 * cw))
        # o maior número de células que não passa do número de letras; se nem a menor
        # grade cabe (tela com poucas letras), usa a menor e duplica algumas letras
        cabem = [c for c in cands if len(c[1]) <= len(real)]
        best = max(cabem, key=lambda c: len(c[1])) if cabem else min(cands, key=lambda c: len(c[1]))
        icw, cells, ncol, nrow = best
        icon_h = nrow * 2 * icw
        name_cw, cta_cw = 30.0, 19.0
        block_h = icon_h + 46 + 2 * name_cw + 24 + 2 * cta_cw
        iy = (SAFE_Y0 + SAFE_Y1) / 2 - block_h / 2
        self.g_icon = Grid(self.font_path, icw, W / 2 - ncol * icw / 2, iy)
        name_w = (len(PROFILE) + 2) * name_cw
        self.g_name = Grid(self.font_path, name_cw, W / 2 - name_w / 2, iy + icon_h + 46)
        cta_w = (len(CTA_FIM) + 2) * cta_cw
        self.g_cta = Grid(self.font_path, cta_cw, W / 2 - cta_w / 2, iy + icon_h + 46 + 2 * name_cw + 24)
        # 3) liga letras -> células na ordem de leitura (o ícone "lê" como a tela);
        #    se sobrar letra, as excedentes (espalhadas por igual) evaporam no lugar
        n, m = len(real), len(cells)
        if n >= m:
            keep = set(int(round(k * (n - 1) / max(1, m - 1))) for k in range(m)) if m > 1 else {0}
            while len(keep) < m:                     # completa por arredondamento
                keep.add(next(k for k in range(n) if k not in keep))
            src = [real[k] for k in sorted(keep)]
            self.morph_extra = [real[k] for k in range(n) if k not in keep]
        else:                                        # poucas letras: algumas se duplicam
            src = [real[int(k * n / m)] for k in range(m)]
            self.morph_extra = []
        rng = np.random.default_rng(13)
        bits = "".join(f"{ord(c):08b}" for c in PROFILE)
        T0 = SCENE3_T + MORPH_HOLD
        self.morph = []
        for k, ((r, c, bit), g) in enumerate(zip(cells, src)):
            ts = T0 + MORPH_SPREAD * (k / max(1, m - 1)) + rng.uniform(-0.05, 0.05)
            tf = FLIP_T0 + FLIP_DUR * (r / max(1, nrow - 1)) + 0.10 * (c / max(1, ncol)) \
                + rng.uniform(0, 0.04)
            self.morph.append(dict(src=g, r=r, c=c, bit=bits[k % len(bits)], ts=ts,
                                   tl=ts + MORPH_FLIGHT, tf=tf, arc=rng.uniform(-1, 1) * MORPH_ARC))
        # fontes intermediárias para a letra encolher no voo (passo de 0,5 px)
        self.morph_fonts = {}
        for g in [g["cw"] for g in glyphs] + [icw]:
            pass
        lo, hi = min(icw, min(g["cw"] for g in glyphs)), max(g["cw"] for g in glyphs)
        q = lo
        while q <= hi + 0.5:
            self.morph_fonts[round(q * 2) / 2] = Grid(self.font_path, q, 0, 0)
            q += 0.5
        # o áudio usa estes tempos: pousos (partículas) e onda binária (ticks)
        self.tl["icon"] = sorted([(e["r"], e["c"], e["bit"], e["tl"]) for e in self.morph],
                                 key=lambda e: e[3])
        self.tl["flip"] = sorted(e["tf"] for e in self.morph) if ICON_BINARY else []
        self.tl["morph"] = (T0, T0 + MORPH_SPREAD + MORPH_FLIGHT)

    # ---------- câmera = tamanho da grade (push-in / pan / pull-out)
    def build_camera(self):
        cw, ch = LAYOUT["cw"], LAYOUT["ch"]
        self.VX0, self.VX1 = SAFE_X0, SAFE_X1
        self.VY0, self.VY1 = SAFE_Y0, self.g_log.y0 - 4
        self.VCX, self.VCY = (self.VX0 + self.VX1) / 2, (self.VY0 + self.VY1) / 2
        E = CAM_EASE
        I = (1.0, self.VCX, self.VCY)
        fx = dict(jolts=[], sweeps=[], surges=[], zooms=[], arrivals=[])
        # abertura: perto da série enquanto o gancho é falado, pan até o título, pull-out
        hdr = self.tl["header"]

        def alvo(i):
            z = min(CAM_ZMAX, max(1.0, (self.VX1 - self.VX0) / ((len(hdr[i][0].text) + 2) * cw)))
            return (z, SAFE_X0 + (self.VX1 - self.VX0) / z / 2, self.g_hdr.y(i) + ch / 2)
        a1, a4 = alvo(0), alvo(len(hdr) - 1)
        t_pan = hdr[2][0].times[0]
        t_arr = t_pan + E
        t_out = max(TEMPOS[0][1] + 0.10, hdr[-1][0].end + 0.60)
        self.intro = [(POWER_T,) + a1, (t_pan,) + a1, (t_arr,) + a4, (t_out,) + a4,
                      (t_out + INTRO_OUT, 1.0, self.VCX, self.VCY)]
        fx["zooms"].append((t_out, -1))
        self.intro_moving = [(t_pan, t_arr + 0.05), (t_out, t_out + INTRO_OUT + 0.05)]
        for b in self.tl["blocks"]:
            L, foc = b["L"], b["focus"]
            keys, segs = [], []
            if b.get("sweep", True):
                fx["sweeps"].append(b["T"])
            efeito = b.get("efeito") or ("passou" if b["ok"] else "falhou")
            if b.get("res_t") is None:
                efeito = None
            if efeito == "passou":
                fx["sweeps"].append(b["res_t"])
                fx["surges"].append(b["res_t"])
            elif efeito == "falhou":
                fx["jolts"].append(b["res_t"])
            if foc:
                n = len(foc)
                h = (b["zout"] - b["zin"] - E * n) / n
                t = b["zin"]
                keys.append((t,) + I)
                zmin = b.get("zmin", CAM_ZMIN)
                for (li, tok) in foc:
                    y, col0, pos = self.alvo(b, li, tok)
                    z = min(b.get("zmax", CAM_ZMAX), max(zmin, (self.VX1 - self.VX0) / ((len(tok) + 14) * cw)))
                    x_end = SAFE_X0 + (col0 + len(tok) + 2) * cw
                    # se der para ler a linha desde o início sem cair abaixo do zoom
                    # mínimo, abre um pouco o enquadramento em vez de cortar o começo
                    z_fit = (self.VX1 - self.VX0) / (x_end - SAFE_X0)
                    if z_fit >= zmin:
                        z = min(z, z_fit)
                    win = (self.VX1 - self.VX0) / z                 # largura visível do mundo
                    if x_end - SAFE_X0 <= win:
                        x = SAFE_X0 + win / 2                       # lê a linha desde o início
                    else:
                        x = x_end - win / 2                         # trecho encostado à direita
                    t += E
                    keys.append((t, z, x, y))
                    a = t
                    t += h
                    keys.append((t, z, x, y))
                    segs.append((a, t, li, pos, len(tok)))
                    fx["arrivals"].append(a)
                keys.append((t + E,) + I)
                fx["zooms"].append((b["zin"], +1))
                fx["zooms"].append((t, -1))
            b["keys"], b["segs"] = keys, segs
        fx["moving"] = list(self.intro_moving)
        for b in self.tl["blocks"]:
            K = b["keys"]
            for i in range(len(K) - 1):
                if K[i][1:] != K[i + 1][1:]:
                    fx["moving"].append((K[i][0], K[i + 1][0] + 0.05))
        self.fx = fx

    def cam_at(self, t):
        for K in [self.intro] + [b["keys"] for b in self.tl["blocks"]]:
            if K and K[0][0] <= t < K[-1][0]:
                for i in range(len(K) - 1):
                    if K[i][0] <= t < K[i + 1][0]:
                        u = (t - K[i][0]) / max(1e-6, K[i + 1][0] - K[i][0])
                        e = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
                        z, cx, cy = [K[i][j] + (K[i + 1][j] - K[i][j]) * e for j in (1, 2, 3)]
                        hw = (self.VX1 - self.VX0) / 2 / z
                        hh = (self.VY1 - self.VY0) / 2 / z
                        cx = min(max(cx, self.VX0 + hw), self.VX1 - hw)
                        cy = min(max(cy, self.VY0 + hh), self.VY1 - hh)
                        if abs(z - 1) < 1e-3:
                            return None
                        return (z, cx, cy)
        return None

    def zfont(self, cw):
        k = round(cw * 4) / 4
        if k not in self.zfonts:
            self.zfonts[k] = Grid(self.font_path, k, 0, 0)
        return self.zfonts[k]

    def _put(self, d, g, x, y, s, fill):
        """Desenha s na grade; com a câmera ativa, cada caractere vai para a sua
        célula transformada, numa fonte do tamanho da célula (nítida em qualquer zoom)."""
        if self.cam is None:
            d.text((x, y + g.dy), s, font=g.font, fill=fill)
            return
        z, cx, cy = self.cam
        zg = self.zfont(g.cw * z)
        Y = self.VCY + (y - cy) * z + zg.dy
        for i, chx in enumerate(s):
            if chx != " ":
                d.text((self.VCX + (x + i * g.cw - cx) * z, Y), chx, font=zg.font, fill=fill)

    def _rect(self, d, x0, y0, x1, y1, fill):
        if self.cam is not None:
            z, cx, cy = self.cam
            x0, x1 = self.VCX + (x0 - cx) * z, self.VCX + (x1 - cx) * z
            y0, y1 = self.VCY + (y0 - cy) * z, self.VCY + (y1 - cy) * z
        d.rectangle([x0, y0, x1, y1], fill=fill)

    def mfont(self, cw):
        return self.morph_fonts[min(self.morph_fonts, key=lambda q: abs(q - cw))]

    # ---------- primitivas
    def txt(self, d, g, x, y, s, lvl):
        if self.capture is not None and s:
            filler = len(s.strip()) >= 4 and set(s.strip()) <= set(".-=")
            for i, chx in enumerate(s):
                if chx != " ":
                    self.capture.append(dict(x=x + i * g.cw, y=y, ch=chx, lvl=min(lvl, 1.0),
                                             cw=g.cw, filler=filler))
        if s and lvl > 0.003:
            self._put(d, g, x, y, s, int(round(min(lvl, 1.0) * 255)))

    def inverse(self, d, g, x, y, s, lvl, raw=False):
        w = len(s) * g.cw
        if self.capture is not None:
            self.capture_rects.append((x, y + 1, x + w - 1, y + g.ch - 2, min(1.0, INV * lvl)))
            for i, chx in enumerate(s):
                if chx not in " []":
                    self.capture.append(dict(x=x + i * g.cw, y=y, ch=chx, lvl=1.0, cw=g.cw, filler=False))
        self._rect(d, x, y + 1, x + w - 1, y + g.ch - 2, int(round(min(1.0, INV * lvl) * 255)))
        # em vídeo inverso os colchetes viram o próprio bloco aceso (exceto em trechos de código)
        self._put(d, g, x, y, s if raw else s.replace("[", " ").replace("]", " "), 0)

    def cursor(self, d, g, x, y, lvl=BRIGHT):
        self._rect(d, x + 1, y + g.ch * 0.14, x + g.cw - 2, y + g.ch * 0.86, int(lvl * 255))

    # ---------- estado
    def focus(self, t):
        cur = None
        for b in self.tl["blocks"]:
            if b["T"] <= t < SCENE3_T:
                cur = b
        return cur

    def block_of(self, L):
        for b in self.tl["blocks"]:
            if b["L"] == L:
                return b
        return None

    def status(self, L, t):
        for b in self.tl["blocks"]:
            if b["L"] != L:
                continue
            if t >= b["res_t"]:
                return ("[ PASSOU ]" if b["ok"] else "[ FALHOU ]"), True
            if t >= b["run0"]:
                anim = ["[ .   ]", "[ ..  ]", "[ ... ]", "[  .. ]", "[   . ]"]
                return anim[int((t - b["run0"]) / 0.11) % len(anim)], False
        return "[ ? ]", False

    # ---------- frame
    def draw(self, t, _img=None):
        img = _img if _img is not None else Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(img)
        if t < POWER_T:
            self.power_on(d, t)
            return img
        if t < SCENE3_T:
            cam = self.cam_at(t) if self.capture is None else None
            if cam is None:
                self.draw_header(d, t)
                self.draw_world(d, t)
            else:                       # mundo desenhado com zoom e recortado no viewport
                wimg = Image.new("L", (W, H), 0)
                wd = ImageDraw.Draw(wimg)
                self.cam = cam
                self.draw_header(wd, t)
                self.draw_world(wd, t)
                self.cam = None
                box = (int(self.VX0), int(self.VY0), int(self.VX1), int(self.VY1))
                img.paste(wimg.crop(box), box[:2])
            self.draw_log(d, t)         # o LOG fica fora da câmera, como linha de status
        else:
            self.draw_end(d, t)
        return img

    def audio_digitacao(self, m, fo, ticks):
        tl = self.tl
        for L in LETTERS:
            sp = tl["opts"][L]
            for t in sp["title"].times[:8]:
                m.add(t, fo.key(), 0.12)
            ticks(sp["title"].times[8:], 0.03, 0.04)
            for c in sp["code"]:
                ticks(c.times, 0.024, 0.05, c.text)

    def audio_blocos(self, m, fo):
        tl = self.tl
        # --- blocos de resolução
        for b in tl["blocks"]:
            relay_degauss(m, b["T"], degauss=False)
            cmd = b["cmd"]
            for i, t in enumerate(cmd.times):
                m.add(t, fo.key(), 0.13 if cmd.text[i] != " " else 0.08)
            m.add(cmd.end + 0.08, fo.key(True), 0.17)                    # Enter
            if b["ok"]:
                span = b["res_t"] - 0.15 - b["run0"]
                for k in range(1, 11):
                    m.add(b["run0"] + span * k / 10, fo.tick(), 0.08)
                compute_blips(m, b["run0"], b["res_t"] - 0.1, 31)
                pass_chord(m, b["res_t"], SCENE3_T - b["res_t"])
            else:
                compute_blips(m, b["run0"], b["res_t"] - 0.05, int(b["T"]))
                error_beep(m, b["res_t"])
            for k in range(5):
                m.add(b["res_t"] + 0.02 + k * 0.018, fo.tick(), 0.05)

    def draw_world(self, d, t):
        self.draw_options(d, t)
        self.draw_prompt(d, t)

    def power_on(self, d, t):
        cx, cy = W / 2, (SAFE_Y0 + SAFE_Y1) / 2
        # ponto -> linha -> tela, em POWER_T (0,3 s): o gancho não pode esperar
        if t < 0.07:
            r = 2 + 70 * t
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        elif t < 0.15:
            hw = (t - 0.07) / 0.08 * W / 2
            d.rectangle([cx - hw, cy - 2, cx + hw, cy + 2], fill=255)
        else:
            k = (t - 0.15) / (POWER_T - 0.15)
            hh = 3 + k * H / 2
            d.rectangle([0, cy - hh, W, cy + hh], fill=int(70 * (1 - k)))
            d.rectangle([0, cy - 2, W, cy + 2], fill=int(255 * (1 - k)))

    def draw_header(self, d, t):
        g = self.g_hdr
        for i, (sp, lvl) in enumerate(self.tl["header"]):
            self.txt(d, g, g.x(0), g.y(i), sp.text[:sp.n(t)], lvl)

    def draw_options(self, d, t):
        g = self.g_code
        fb = self.focus(t)
        for L in LETTERS:
            o, sp = OPTIONS[L], self.tl["opts"][L]
            y0 = self.opt_y[L]
            k = 1.0 if (fb is None or fb["L"] == L) else 0.30
            n = sp["title"].n(t)
            if n < len(sp["title"].text):                  # ainda digitando
                vis = sp["title"].text[:n]
                self.txt(d, g, g.x(0), y0, vis[:8], BRIGHT * k)
                self.txt(d, g, g.x(8), y0, vis[8:], DIM * k)
            elif n > 0:
                st, inv = self.status(L, t)
                line = title_line(L, st, self.cols_code)
                cs = len(line) - len(st)
                self.txt(d, g, g.x(0), y0, line[:8], BRIGHT * k)
                self.txt(d, g, g.x(8), y0, line[8:cs], DIM * k)
                if inv:
                    lvl = (1.0 if k == 1.0 else 0.5)
                    if fb is not None and fb["L"] == L and t - [b for b in self.tl["blocks"] if b["L"] == L][0]["res_t"] < 0.10:
                        lvl = 1.25                          # flash no instante da troca
                    self.inverse(d, g, g.x(cs), y0, st, min(lvl, 1.25))
                else:
                    self.txt(d, g, g.x(cs), y0, st, (BRIGHT if st != "[ ? ]" else NORM) * k)
            marks = o["mark"] if (fb is not None and fb["L"] == L and t >= fb["T"] + 0.3) else []
            bL = self.block_of(L)
            for i, csp in enumerate(sp["code"]):
                yy = y0 + (i + 1) * g.ch
                s = csp.text[:csp.n(t)]
                boost = 1.0
                if bL is not None and not bL["ok"] and 0 <= t - bL["res_t"] < GLITCH_DUR:
                    s = glitch(s, int(t * FPS) * 31 + i)           # dados corrompidos
                if bL is not None and bL["ok"] and 0 <= t - bL["res_t"] - 0.06 * i < 0.16:
                    boost = 1.3                                    # onda de brilho no PASSOU
                if i in marks:
                    self.txt(d, g, g.x(0), yy, ">", BRIGHT)
                    self.txt(d, g, g.x(2), yy, s[2:], BRIGHT * boost)
                else:
                    self.txt(d, g, g.x(0), yy, s, NORM * k * boost)
            # trecho do bug em vídeo inverso enquanto a câmera está nele
            if fb is not None and fb["L"] == L:
                for (a, b_, li, pos, n) in fb["segs"]:
                    if a - 0.05 <= t < b_ + 0.15:
                        tok = OPTIONS[L]["code"][li][pos:pos + n]
                        lvl = 1.25 if t - a < 0.08 else 1.0
                        self.inverse(d, g, g.x(2 + pos), y0 + (li + 1) * g.ch, tok, lvl, raw=True)

    def draw_prompt(self, d, t):
        g = self.g_code
        ys = [self.prompt_y + r * g.ch for r in range(PROMPT_ROWS)]
        fb = self.focus(t)
        if fb is None:
            if t >= self.tl["prompt_t"]:
                self.txt(d, g, g.x(0), ys[0], ">", BRIGHT)
                if blink(t - self.tl["prompt_t"]):
                    self.cursor(d, g, g.x(2), ys[0])
            c0, c1 = self.tl["count"]
            if c0 <= t < c1:                               # contagem regressiva
                rem = c1 - t
                nb = int(round(10 * rem / (c1 - c0)))
                self.txt(d, g, g.x(2), ys[1], "AGUARDANDO RESPOSTA", NORM)
                self.txt(d, g, g.x(2), ys[2], "[" + "#" * nb + "." * (10 - nb) + "]", NORM)
                self.txt(d, g, g.x(15), ys[2], f"{math.ceil(rem):d}s", BRIGHT)
            return
        cmd = fb["cmd"]
        s = cmd.text[:cmd.n(t)]
        self.txt(d, g, g.x(0), ys[0], "> " + s, BRIGHT)
        if t < cmd.times[0]:
            show = blink(t - fb["T"])
        elif t < cmd.end + 0.08:
            show = True                                    # cursor sólido enquanto digita
        else:
            show = t >= fb["res_t"] and blink(t - fb["res_t"])
        if show:
            self.cursor(d, g, g.x(2 + len(s)), ys[0])
        # trace passo a passo (o último quadro fica na tela depois do resultado)
        k = bisect_right(fb["tr_t"], t) - 1
        if fb["trace"] and t >= fb["run0"] and k >= 0:
            l1, l2 = fb["trace"][k]
            fresh = t - fb["tr_t"][k] < 0.07
            lv = DIM if t >= fb["res_t"] else (BRIGHT if fresh else NORM)
            self.txt(d, g, g.x(2), ys[1], l1, lv)
            self.txt(d, g, g.x(2), ys[2], l2, lv if fb["ok"] else (BRIGHT if t < fb["res_t"] else NORM))
        elif fb["run0"] <= t < fb["res_t"]:
            dots = "." * (1 + int((t - fb["run0"]) / 0.18) % 3)
            self.txt(d, g, g.x(2), ys[1], "executando" + dots, DIM)
        if t >= fb["res_t"]:
            res = OPTIONS[fb["L"]]["res"]
            i = res.find("ESPERADO")
            lv = 1.25 if t - fb["res_t"] < 0.08 else BRIGHT
            if i < 0:
                self.txt(d, g, g.x(2), ys[3], res, lv)
            else:
                self.txt(d, g, g.x(2), ys[3], res[:i], lv)
                self.txt(d, g, g.x(2 + i), ys[3], res[i:], NORM)

    def draw_log(self, d, t):
        g = self.g_log
        t_on = POWER_T
        n_d = int(min(1.0, max(0.0, (t - t_on) / 0.12)) * self.cols)
        self.txt(d, g, g.x(0), g.y(0), "-" * n_d, DIM)
        if t < t_on + 0.12:
            return
        self.inverse(d, g, g.x(0), g.y(1), "[ LOG ]", 1.0)
        self.txt(d, g, g.x(8), g.y(1), ">", BRIGHT)
        for lg in self.tl["logs"]:
            if lg["a"] <= t < lg["b"]:
                for li, sp in enumerate(lg["lines"]):
                    self.txt(d, g, g.x(LOG_TXT0), g.y(1 + li), sp.text[:sp.n(t)], BRIGHT)

    def draw_end(self, d, t):
        T0 = SCENE3_T + MORPH_HOLD
        u_hold = min(1.0, (t - SCENE3_T) / MORPH_HOLD)
        # tags em vídeo inverso descarregam (o bloco aceso apaga em 0,35 s)
        for (x0, y0, x1, y1, lvl) in self.capture_rects:
            k = lvl * (1 - u_hold) ** 1.5
            if k > 0.004:
                d.rectangle([x0, y0, x1, y1], fill=int(k * 255))
        # pontilhados, réguas e separadores apagam no lugar
        if u_hold < 1:
            for g in self.morph_filler:
                gr = self.mfont(g["cw"])
                self.txt(d, gr, g["x"], g["y"], g["ch"], g["lvl"] * (1 - u_hold))
        # letras excedentes evaporam enquanto as outras voam
        u_ex = (t - T0) / 0.9
        if u_ex < 1:
            for g in self.morph_extra:
                gr = self.mfont(g["cw"])
                self.txt(d, gr, g["x"], min(g["y"] + 14 * max(0, u_ex), SAFE_Y1 - 2 * g["cw"] - 6), g["ch"],
                         g["lvl"] * (1 - max(0.0, u_ex)))
        gi = self.g_icon
        for e in self.morph:
            g = e["src"]
            x1, y1 = gi.x(e["c"]), gi.y(e["r"])
            if t < e["ts"]:                                   # ainda no lugar original
                self.txt(d, self.mfont(g["cw"]), g["x"], g["y"], g["ch"], g["lvl"])
            elif t < e["tl"]:                                 # em voo
                u = (t - e["ts"]) / MORPH_FLIGHT
                k = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2     # easeInOutCubic
                dx, dy = x1 - g["x"], y1 - g["y"]
                ln = math.hypot(dx, dy) or 1.0
                off = e["arc"] * math.sin(math.pi * k)
                x = g["x"] + dx * k - dy / ln * off
                y = g["y"] + dy * k + dx / ln * off
                cw = g["cw"] + (gi.cw - g["cw"]) * k
                x = min(max(x, SAFE_X0), SAFE_X1 - cw - 2)      # o arco não sai da safe zone
                y = min(max(y, SAFE_Y0 + 16), SAFE_Y1 - 2 * cw - 6)
                # em voo fica um pouco abaixo do brilho final, para os cruzamentos
                # não estourarem em blocos; acende de vez no pouso
                lvl = g["lvl"] + (0.78 - g["lvl"]) * k
                self.txt(d, self.mfont(cw), x, y, g["ch"], lvl)
            else:                                             # pousou na célula
                ch = e["bit"] if (ICON_BINARY and t >= e["tf"]) else g["ch"]
                lvl = BRIGHT
                if t - e["tl"] < 0.06 or (ICON_BINARY and 0 <= t - e["tf"] < 0.05):
                    lvl = 1.25                                # flash curto (pouso / virada)
                self.txt(d, gi, x1, y1, ch, lvl)
        gn = self.g_name
        sp = self.tl["name"]
        cta = self.tl["cta"]
        if t >= sp.times[0] - 0.4:
            s = sp.text[:sp.n(t)]
            self.txt(d, gn, gn.x(0), gn.y(0), s, BRIGHT)
            typing = sp.times[0] <= t < sp.end + 0.05
            if t < cta.times[0] and (typing or blink(t - sp.end)):
                self.cursor(d, gn, gn.x(len(s) + (1 if len(s) == len(sp.text) else 0)), gn.y(0))
        # chamada final, digitada à mão embaixo do nome; o cursor passa para ela
        if t >= cta.times[0]:
            gc = self.g_cta
            s = cta.text[:cta.n(t)]
            self.txt(d, gc, gc.x(0), gc.y(0), s, NORM)
            if cta.times[0] <= t < cta.end + 0.05 or blink(t - cta.end):
                self.cursor(d, gc, gc.x(len(s) + (1 if len(s) == len(cta.text) else 0)), gc.y(0), NORM)

class SceneBug(Scene):
    """Bug hunt: 1 código com as linhas numeradas na margem. O espectador comenta a linha."""

    def layout(self, top, log_y, ch):
        n = len(CODIGO)
        used = (1 + n + PROMPT_ROWS) * ch
        wsum = GAPS["hdr"] + GAPS["prompt"] + GAPS["log"]
        unit = max(0.0, (log_y - top) - used) / wsum
        self.status_y = top + GAPS["hdr"] * unit
        self.code_y = self.status_y + ch
        self.prompt_y = self.code_y + n * ch + GAPS["prompt"] * unit

    def alvo(self, b, li, tok):
        line = BUG["correcao"] if b["L"] == "fix" else CODIGO[li]
        pos = line.find(tok)
        assert pos >= 0, f"trecho não encontrado: {tok!r} em {line!r}"
        return self.code_y + li * LAYOUT["ch"] + LAYOUT["ch"] / 2, GUT + pos, pos

    def bloco(self, k):
        return next(b for b in self.tl["blocks"] if b["L"] == k)

    # ---------- estado
    def linha_atual(self, i, t):
        """Texto da linha i no instante t (digitação inicial e, na linha do bug, a edição)."""
        sp = self.tl["code"]["code"][i]
        s = sp.text[:sp.n(t)]
        if i == BUG["linha"] - 1:
            ed = self.bloco("fix")["edit"]
            ty = ed["typed"]
            t_ini = ed["erase"][0] if ed["erase"] else (ty.times[0] if ty.times else math.inf)
            if t >= t_ini:
                if ty.times and t >= ty.times[0]:
                    s = ed["new"][:ed["p"] + ty.n(t)]
                else:
                    s = ed["old"][:len(ed["old"]) - bisect_right(ed["erase"], t)]
        return s

    def editando(self, t):
        ed = self.bloco("fix")["edit"]
        ty = ed["typed"]
        t0 = ed["erase"][0] if ed["erase"] else (ty.times[0] if ty.times else math.inf)
        t1 = (ty.end if ty.times else t0) + 0.08
        return t0 - 0.1 <= t < t1, t1

    def margem(self, i, t):
        """Margem da linha i: número, '??' (suspeita), 'ok' (inocentada) ou '!!' (o bug)."""
        num = f"{i + 1:>2}"
        if i == BUG["linha"] - 1:
            bb = self.bloco("bug")
            if bb["segs"] and t >= bb["segs"][0][0]:
                _, fim_ed = self.editando(t)
                return ("!!", BRIGHT) if t < fim_ed else (num, BRIGHT)
        for j, (li, _) in enumerate(SUSPEITAS):
            if li - 1 == i:
                b = self.bloco(f"s{j + 1}")
                if b["segs"] and b["zin"] + CAM_EASE <= t < b["clear_t"]:
                    return "??", BRIGHT
                if t >= b["clear_t"]:
                    return "ok", DIM
        return num, None

    def status_bug(self, t):
        te, fx = self.bloco("teste"), self.bloco("fix")
        anim = ["[ .   ]", "[ ..  ]", "[ ... ]", "[  .. ]", "[   . ]"]
        if t >= fx["res_t"]:
            return "[ PASSOU ]", True, fx["res_t"]
        if t >= fx["run0"]:
            return anim[int((t - fx["run0"]) / 0.11) % len(anim)], False, None
        if t >= te["res_t"]:
            return "[ FALHOU ]", True, te["res_t"]
        if t >= te["run0"]:
            return anim[int((t - te["run0"]) / 0.11) % len(anim)], False, None
        return "[ ? ]", False, None

    # ---------- desenho
    def draw_world(self, d, t):
        g = self.g_code
        ch = g.ch
        fb = self.focus(t)
        # assinatura + status
        sp = self.tl["code"]["title"]
        n = sp.n(t)
        if n < len(sp.text):
            vis = sp.text[:n]
            self.txt(d, g, g.x(0), self.status_y, vis[:len(DEF)], BRIGHT)
            self.txt(d, g, g.x(len(DEF)), self.status_y, vis[len(DEF):], DIM)
        elif n > 0:
            st, inv, t_res = self.status_bug(t)
            line = status_line(st, self.cols_code)
            cs = len(line) - len(st)
            self.txt(d, g, g.x(0), self.status_y, DEF, BRIGHT)
            self.txt(d, g, g.x(len(DEF)), self.status_y, line[len(DEF):cs], DIM)
            if inv:
                self.inverse(d, g, g.x(cs), self.status_y, st, 1.25 if t - t_res < 0.10 else 1.0)
            else:
                self.txt(d, g, g.x(cs), self.status_y, st, BRIGHT if st != "[ ? ]" else NORM)
        # linhas do código
        te, fxb = self.bloco("teste"), self.bloco("fix")
        foco_li = None
        if fb is not None and fb["focus"] and fb["zin"] <= t < fb["zout"] + CAM_EASE:
            foco_li = fb["focus"][0][0]
        edit_on, edit_fim = self.editando(t)
        for i in range(len(CODIGO)):
            y = self.code_y + i * ch
            s = self.linha_atual(i, t)
            k = 1.0 if (foco_li is None or foco_li == i) else 0.45
            boost = 1.0
            if 0 <= t - te["res_t"] < GLITCH_DUR:
                s = glitch(s, int(t * FPS) * 31 + i)                  # dados corrompidos
            if 0 <= t - fxb["res_t"] - 0.06 * i < 0.16:
                boost = 1.3                                            # onda de brilho no PASSOU
            mg, mlvl = self.margem(i, t)
            if self.tl["code"]["code"][i].n(t) == 0:
                mg = ""                                                # a margem nasce com a linha
            self.txt(d, g, g.x(0), y, mg, (mlvl if mlvl is not None else DIM) * (1.0 if mlvl else k))
            lvl = (BRIGHT if foco_li == i else NORM * k) * boost
            if i == BUG["linha"] - 1 and edit_fim <= t < fxb["res_t"] + 0.6:
                ed = fxb["edit"]
                self.txt(d, g, g.x(GUT), y, s[:ed["p"]], lvl)
                self.txt(d, g, g.x(GUT + ed["p"]), y, s[ed["p"]:], 1.25 if t - edit_fim < 0.12 else BRIGHT)
            else:
                self.txt(d, g, g.x(GUT), y, s, lvl)
            if i == BUG["linha"] - 1 and edit_on:
                self.cursor(d, g, g.x(GUT + len(s)), y)
        # trecho em vídeo inverso enquanto a câmera está nele (suspeito: bloco mais fraco)
        if fb is not None and fb["L"] != "fix":
            for (a, b_, li, pos, n) in fb["segs"]:
                if a - 0.05 <= t < b_ + 0.15:
                    tok = CODIGO[li][pos:pos + n]
                    forte = fb["L"] == "bug"
                    lvl = (1.25 if t - a < 0.08 else 1.0) if forte else 0.55
                    self.inverse(d, g, g.x(GUT + pos), self.code_y + li * ch, tok, lvl, raw=True)
        self.draw_console(d, t)

    def draw_console(self, d, t):
        g = self.g_code
        ys = [self.prompt_y + r * g.ch for r in range(PROMPT_ROWS)]
        cb = None
        for b in self.tl["blocks"]:
            if b["cmd"] is not None and t >= b["cmd"].times[0] - 0.35 and t < SCENE3_T:
                cb = b
        if cb is None:
            if t >= self.tl["prompt_t"]:
                self.txt(d, g, g.x(0), ys[0], ">", BRIGHT)
                if blink(t - self.tl["prompt_t"]):
                    self.cursor(d, g, g.x(2), ys[0])
            c0, c1 = self.tl["count"]
            if c0 <= t < c1:                               # contagem regressiva
                rem = c1 - t
                nb = int(round(10 * rem / (c1 - c0)))
                self.txt(d, g, g.x(2), ys[1], "AGUARDANDO RESPOSTA", NORM)
                self.txt(d, g, g.x(2), ys[2], "[" + "#" * nb + "." * (10 - nb) + "]", NORM)
                self.txt(d, g, g.x(15), ys[2], f"{math.ceil(rem):d}s", BRIGHT)
            return
        cmd = cb["cmd"]
        s = cmd.text[:cmd.n(t)]
        self.txt(d, g, g.x(0), ys[0], "> " + s, BRIGHT)
        res_t = cb["res_t"] if cb["res_t"] is not None else math.inf
        if t < cmd.times[0]:
            show = blink(t - cb["T"])
        elif t < cmd.end + 0.08:
            show = True
        else:
            show = t >= res_t and blink(t - res_t)
        if show:
            self.cursor(d, g, g.x(2 + len(s)), ys[0])
        k = bisect_right(cb["tr_t"], t) - 1
        if cb["trace"] and t >= cb["run0"] and k >= 0:
            l1, l2 = cb["trace"][k]
            fresh = t - cb["tr_t"][k] < 0.07
            lv = DIM if t >= res_t else (BRIGHT if fresh else NORM)
            self.txt(d, g, g.x(2), ys[1], l1, lv)
            self.txt(d, g, g.x(2), ys[2], l2, lv if cb["ok"] else (BRIGHT if t < res_t else NORM))
        elif cb["run0"] <= t < res_t and not cb["trace"]:
            dots = "." * (1 + int((t - cb["run0"]) / 0.18) % 3)
            self.txt(d, g, g.x(2), ys[1], "executando" + dots, DIM)
        if t >= res_t:
            res = cb["res"]
            i = res.find("ESPERADO")
            lv = 1.25 if t - res_t < 0.08 else BRIGHT
            if i < 0:
                self.txt(d, g, g.x(2), ys[3], res, lv)
            else:
                self.txt(d, g, g.x(2), ys[3], res[:i], lv)
                self.txt(d, g, g.x(2 + i), ys[3], res[i:], NORM)

    # ---------- áudio
    def audio_digitacao(self, m, fo, ticks):
        sp = self.tl["code"]["title"]
        for t in sp.times[:3]:
            m.add(t, fo.key(), 0.12)
        ticks(sp.times[3:], 0.03, 0.045, sp.text[3:])
        for c in self.tl["code"]["code"]:
            ticks(c.times, 0.024, 0.05, c.text)

    def audio_blocos(self, m, fo):
        for b in self.tl["blocks"]:
            if b["sweep"]:
                relay_degauss(m, b["T"], degauss=False)
            cmd = b["cmd"]
            if cmd is not None:
                for i, t in enumerate(cmd.times):
                    m.add(t, fo.key(), (0.13 if cmd.text[i] != " " else 0.08) * (0.7 if b["L"] == "bug" else 1.0))
                m.add(cmd.end + 0.08, fo.key(True), 0.17)               # Enter
            k = b["L"]
            if k.startswith("s"):                                      # suspeito inocentado
                for j, f in enumerate((1318.5, 987.77)):
                    nn = int(0.05 * SR)
                    sq = signal.sosfilt(lp(3500), polyblep_square(np.full(nn, f))) * env(nn, 0.001, 0.018)
                    m.add(b["clear_t"] + j * 0.06, sq, 0.028, send=0.2)
            elif k == "bug" and b["segs"]:                             # culpado: pulso grave
                nn = int(0.22 * SR)
                tt = np.arange(nn) / SR
                sq = signal.sosfilt(lp(500), polyblep_square(np.full(nn, 87.3))) * np.exp(-tt / 0.07)
                m.add(b["segs"][0][0] + 0.02, sq, 0.07, send=0.25)
            elif k == "teste":
                compute_blips(m, b["run0"], b["res_t"] - 0.05, int(b["T"]))
                error_beep(m, b["res_t"])
            elif k == "fix":
                ed = b["edit"]
                for t in ed["erase"]:                                  # backspace: tecla mais seca
                    m.add(t, fo.key(), 0.07)
                for i, t in enumerate(ed["typed"].times):
                    m.add(t, fo.key(), 0.13 if ed["typed"].text[i] != " " else 0.08)
                span = b["res_t"] - 0.15 - b["run0"]
                for j in range(1, 11):
                    m.add(b["run0"] + span * j / 10, fo.tick(), 0.08)
                compute_blips(m, b["run0"], b["res_t"] - 0.1, 31)
                pass_chord(m, b["res_t"], SCENE3_T - b["res_t"])
            if b["res_t"] is not None:
                for j in range(5):
                    m.add(b["res_t"] + 0.02 + j * 0.018, fo.tick(), 0.05)


class SceneSaida(Scene):
    """Saída misteriosa: o programa (com ponteiro de execução) e as 4 saídas A-D."""

    def layout(self, top, log_y, ch):
        n = len(CODIGO)
        used = (n + 4 + PROMPT_ROWS) * ch
        wsum = GAPS["hdr"] + GAPS["opt"] + GAPS["prompt"] + GAPS["log"]
        unit = max(0.0, (log_y - top) - used) / wsum
        self.code_y = top + GAPS["hdr"] * unit
        self.opt_y0 = self.code_y + n * ch + GAPS["opt"] * unit
        self.prompt_y = self.opt_y0 + 4 * ch + GAPS["prompt"] * unit

    def alvo(self, b, li, tok):
        line = CODIGO[li]
        pos = line.find(tok)
        assert pos >= 0, f"trecho não encontrado: {tok!r} em {line!r}"
        ch = LAYOUT["ch"]
        y_linha = self.code_y + li * ch + ch / 2
        y_vars = self.prompt_y + 2 * ch                  # meio das 2 linhas de variáveis
        return (y_linha + y_vars) / 2, GUT_S + pos, pos

    def bloco(self, k):
        return next((b for b in self.tl["blocks"] if b["L"] == k), None)

    def passo_atual(self, t):
        """O último passo do trace que já começou (o ponteiro fica nele até a revelação)."""
        cur = None
        for b in self.tl["blocks"]:
            if b["L"].startswith("passo") and t >= b["zin"]:
                cur = b
        rv = self.bloco("revela")
        return None if (cur is None or t >= rv["T"]) else cur

    def draw_world(self, d, t):
        g = self.g_code
        ch = g.ch
        fb = self.focus(t)
        pa = self.passo_atual(t)
        rv, el = self.bloco("revela"), self.bloco("elimina")
        foco_li = None
        if fb is not None and fb["focus"] and fb["zin"] <= t < fb["zout"] + CAM_EASE:
            foco_li = fb["focus"][0][0]
        ptr = pa["focus"][0][0] if pa is not None else None
        # o programa
        for i, sp in enumerate(self.tl["code"]):
            y = self.code_y + i * ch
            s = sp.text[:sp.n(t)]
            k = 1.0 if (foco_li is None or foco_li == i) else 0.45
            boost = 1.3 if 0 <= t - rv["res_t"] - 0.06 * i < 0.16 else 1.0
            if ptr == i:
                self.txt(d, g, g.x(0), y, ">", BRIGHT)
            self.txt(d, g, g.x(GUT_S), y, s, (BRIGHT if foco_li == i else NORM * k) * boost)
        if fb is not None and fb["L"].startswith("passo"):
            for (a, b_, li, pos, n) in fb["segs"]:
                if a - 0.05 <= t < b_ + 0.15:
                    self.inverse(d, g, g.x(GUT_S + pos), self.code_y + li * ch,
                                 CODIGO[li][pos:pos + n], 1.25 if t - a < 0.08 else 1.0, raw=True)
        # as 4 saídas
        for j, L in enumerate(LETTERS):
            y = self.opt_y0 + j * ch
            sp = self.tl["opts"][L]
            s = sp.text[:sp.n(t)]
            if not s:
                continue
            ts = el["strikes"].get(L)
            if ts is not None and t >= ts:                       # eliminada
                if t - ts < GLITCH_DUR:
                    self.txt(d, g, g.x(0), y, glitch(s, int(t * FPS) * 17 + j), NORM)
                else:
                    self.txt(d, g, g.x(0), y, "x", DIM)
                    self.txt(d, g, g.x(3), y, s[3:], DIM * 0.7)
            elif L == CORRETA and t >= rv["res_t"]:              # a certa
                self.inverse(d, g, g.x(0), y, L, 1.25 if t - rv["res_t"] < 0.10 else 1.0)
                boost = 1.3 if 0 <= t - rv["res_t"] - 0.15 < 0.3 else 1.0
                self.txt(d, g, g.x(3), y, s[3:], BRIGHT * boost)
            else:
                self.txt(d, g, g.x(0), y, s[:1], BRIGHT)
                self.txt(d, g, g.x(3), y, s[3:], NORM)
        self.draw_console(d, t)

    def draw_console(self, d, t):
        g = self.g_code
        ys = [self.prompt_y + r * g.ch for r in range(PROMPT_ROWS)]
        p1, rv, lc = self.bloco("passo1"), self.bloco("revela"), self.bloco("licao")
        if t < p1["cmd"].times[0] - 0.35:                       # espera + contagem regressiva
            if t >= self.tl["prompt_t"]:
                self.txt(d, g, g.x(0), ys[0], ">", BRIGHT)
                if blink(t - self.tl["prompt_t"]):
                    self.cursor(d, g, g.x(2), ys[0])
            c0, c1 = self.tl["count"]
            if c0 <= t < c1:
                rem = c1 - t
                nb = int(round(10 * rem / (c1 - c0)))
                self.txt(d, g, g.x(2), ys[1], "AGUARDANDO RESPOSTA", NORM)
                self.txt(d, g, g.x(2), ys[2], "[" + "#" * nb + "." * (10 - nb) + "]", NORM)
                self.txt(d, g, g.x(15), ys[2], f"{math.ceil(rem):d}s", BRIGHT)
            return
        if t < rv["cmd"].times[0] - 0.35:                       # trace: variáveis por passo
            cmd = p1["cmd"]
            self.txt(d, g, g.x(0), ys[0], "> " + cmd.text[:cmd.n(t)], BRIGHT)
            cur = None
            for b in self.tl["blocks"]:
                if b["L"].startswith("passo") and t >= b["vars"][0].times[0]:
                    cur = b
            if cur is not None:
                for r, sp in enumerate(cur["vars"]):
                    fresh = sp.times and t - sp.end < 0.25
                    self.txt(d, g, g.x(2), ys[1 + r], sp.text[:sp.n(t)], BRIGHT if fresh else NORM)
            return
        # roda de verdade: o comando, a saída real e (na lição) a correção
        cmd = rv["cmd"]
        s = cmd.text[:cmd.n(t)]
        self.txt(d, g, g.x(0), ys[0], "> " + s, BRIGHT)
        if t < cmd.end + 0.08:
            self.cursor(d, g, g.x(2 + len(s)), ys[0])
        out = rv["out"]
        lv = 1.25 if 0 <= t - rv["res_t"] < 0.08 else (BRIGHT if t >= rv["res_t"] else NORM)
        self.txt(d, g, g.x(0), ys[1], "-> " + out.text[:out.n(t)] if out.n(t) else "", lv)
        if lc is not None and t >= lc["cmd"].times[0] - 0.2:
            c = lc["cmd"]
            sl = c.text[:c.n(t)]
            self.txt(d, g, g.x(0), ys[2], "> " + sl, BRIGHT)
            if t < c.end + 0.08 or blink(t - c.end):
                self.cursor(d, g, g.x(2 + len(sl)), ys[2])
            o = lc["out"]
            self.txt(d, g, g.x(0), ys[3], o.text[:o.n(t)], NORM)

    # ---------- áudio
    def audio_digitacao(self, m, fo, ticks):
        for c in self.tl["code"]:
            ticks(c.times, 0.024, 0.05, c.text)
        for L in LETTERS:
            sp = self.tl["opts"][L]
            for t in sp.times[:1]:
                m.add(t, fo.key(), 0.12)
            ticks(sp.times[3:], 0.03, 0.04, sp.text[3:])

    def audio_blocos(self, m, fo):
        def teclas(sp, g=0.13):
            for i, t in enumerate(sp.times):
                m.add(t, fo.key(), g if sp.text[i] != " " else g * 0.6)
            m.add(sp.end + 0.08, fo.key(True), 0.17)               # Enter

        def teletipo(sp, gain=0.05):
            last = -1
            for i, t in enumerate(sp.times):
                if sp.text[i] != " " and t - last >= 0.024:
                    m.add(t, fo.tick(), gain)
                    last = t
        for b in self.tl["blocks"]:
            k = b["L"]
            if b["sweep"]:
                relay_degauss(m, b["T"], degauss=False)
            if k.startswith("passo"):
                if b["cmd"] is not None:
                    teclas(b["cmd"], 0.09)
                for sp in b["vars"]:
                    teletipo(sp, 0.045)
            elif k == "elimina":                                    # cada saída riscada: bip grave curto
                for L, ts in b["strikes"].items():
                    nn = int(0.16 * SR)
                    tt = np.arange(nn) / SR
                    sq = signal.sosfilt(lp(1800), polyblep_square(np.full(nn, 146.8))) * np.exp(-tt / 0.05)
                    m.add(ts, sq, 0.07, send=0.15)
                    crackle(m, ts, dur=0.12, seed=int(ts * 10))
            elif k == "revela":
                teclas(b["cmd"])
                teletipo(b["out"], 0.06)
                compute_blips(m, b["run0"], b["res_t"] - 0.1, 31)
                pass_chord(m, b["res_t"], SCENE3_T - b["res_t"])
                for j in range(5):
                    m.add(b["res_t"] + 0.02 + j * 0.018, fo.tick(), 0.05)
            elif k == "licao":
                teclas(b["cmd"], 0.10)
                teletipo(b["out"], 0.04)


class SceneTurbo(Scene):
    """Antes e depois: a versão lenta e a rápida, cronômetro real e as 4 faixas A-D."""

    def layout(self, top, log_y, ch):
        n = len(turbo_linhas())
        used = (n + 4 + PROMPT_ROWS) * ch
        wsum = GAPS["hdr"] + GAPS["opt"] + GAPS["prompt"] + GAPS["log"]
        unit = max(0.0, (log_y - top) - used) / wsum
        self.code_y = top + GAPS["hdr"] * unit
        self.opt_y0 = self.code_y + n * ch + GAPS["opt"] * unit
        self.prompt_y = self.opt_y0 + 4 * ch + GAPS["prompt"] * unit

    def alvo(self, b, li, tok):
        line = turbo_linhas()[li][1]
        pos = line.find(tok)
        assert pos >= 0, f"trecho não encontrado: {tok!r} em {line!r}"
        return self.code_y + li * LAYOUT["ch"] + LAYOUT["ch"] / 2, pos, pos

    def bloco(self, k):
        return next((b for b in self.tl["blocks"] if b["L"] == k), None)

    def status_run(self, k, t):
        b = self.bloco(k)
        if t < b["run0"]:
            return "[ ? ]", None
        if t < b["run_end"]:
            anim = ["[ .   ]", "[ ..  ]", "[ ... ]", "[  .. ]", "[   . ]"]
            return anim[int((t - b["run0"]) / 0.11) % len(anim)], None
        return f"[ {fmt_t(b['t_real'])} ]", b["run_end"]

    def draw_world(self, d, t):
        g = self.g_code
        ch = g.ch
        fb = self.focus(t)
        pl = self.bloco("placar")
        foco_li = None
        if fb is not None and fb["focus"] and fb["zin"] <= t < fb["zout"] + CAM_EASE:
            foco_li = fb["focus"][0][0]
        nome_bloco = {"ANTES": "antes", "DEPOIS": "depois"}
        for i, (kind, sp) in enumerate(self.tl["code"]):
            if kind == "vazio":
                continue
            y = self.code_y + i * ch
            s = sp.text[:sp.n(t)]
            k = 1.0 if (foco_li is None or foco_li == i) else 0.45
            boost = 1.3 if (kind == "depois" and 0 <= t - pl["res_t"] - 0.06 * i < 0.16) else 1.0
            if kind == "titulo":
                nome = sp.text.split(" ")[0]
                if sp.n(t) < len(sp.text):
                    self.txt(d, g, g.x(0), y, s[:len(nome)], BRIGHT * k)
                    self.txt(d, g, g.x(len(nome)), y, s[len(nome):], DIM * k)
                    continue
                st, t_fim = self.status_run(nome_bloco[nome], t)
                line = titulo_turbo(nome, st, self.cols_code)
                cs = len(line) - len(st)
                self.txt(d, g, g.x(0), y, nome, BRIGHT * k)
                self.txt(d, g, g.x(len(nome)), y, line[len(nome):cs], DIM * k)
                if t_fim is not None:
                    lv = 0.7 if nome == "ANTES" else 1.0
                    self.inverse(d, g, g.x(cs), y, st, 1.25 if t - t_fim < 0.10 else lv)
                else:
                    self.txt(d, g, g.x(cs), y, st, (NORM if st == "[ ? ]" else BRIGHT) * k)
            else:
                lvl = (NORM * 0.8 if kind == "prep" else NORM) * k
                self.txt(d, g, g.x(0), y, s, (BRIGHT if foco_li == i else lvl) * boost)
        if fb is not None and fb["L"] in ("antes", "depois"):
            for (a, b_, li, pos, n) in fb["segs"]:
                if a - 0.05 <= t < b_ + 0.15:
                    line = turbo_linhas()[li][1]
                    self.inverse(d, g, g.x(pos), self.code_y + li * ch, line[pos:pos + n],
                                 1.25 if t - a < 0.08 else 1.0, raw=True)
        # as 4 faixas
        for j, L in enumerate(LETTERS):
            y = self.opt_y0 + j * ch
            sp = self.tl["opts"][L]
            s = sp.text[:sp.n(t)]
            if not s:
                continue
            if t >= pl["res_t"]:
                if L == CORRETA:
                    self.inverse(d, g, g.x(0), y, L, 1.25 if t - pl["res_t"] < 0.10 else 1.0)
                    bo = 1.3 if 0 <= t - pl["res_t"] - 0.15 < 0.3 else 1.0
                    self.txt(d, g, g.x(3), y, s[3:], BRIGHT * bo)
                else:
                    self.txt(d, g, g.x(0), y, s, DIM)
            else:
                self.txt(d, g, g.x(0), y, s[:1], BRIGHT)
                self.txt(d, g, g.x(3), y, s[3:], NORM)
        self.draw_console(d, t)

    def draw_console(self, d, t):
        g = self.g_code
        ys = [self.prompt_y + r * g.ch for r in range(PROMPT_ROWS)]
        an, pl, lc = self.bloco("antes"), self.bloco("placar"), self.bloco("licao")
        if t < an["cmd"].times[0] - 0.35:                       # espera + contagem regressiva
            if t >= self.tl["prompt_t"]:
                self.txt(d, g, g.x(0), ys[0], ">", BRIGHT)
                if blink(t - self.tl["prompt_t"]):
                    self.cursor(d, g, g.x(2), ys[0])
            c0, c1 = self.tl["count"]
            if c0 <= t < c1:
                rem = c1 - t
                nb = int(round(10 * rem / (c1 - c0)))
                self.txt(d, g, g.x(2), ys[1], "AGUARDANDO RESPOSTA", NORM)
                self.txt(d, g, g.x(2), ys[2], "[" + "#" * nb + "." * (10 - nb) + "]", NORM)
                self.txt(d, g, g.x(15), ys[2], f"{math.ceil(rem):d}s", BRIGHT)
            return
        if t < pl["T"]:                                         # uma das execuções
            b = an
            dp = self.bloco("depois")
            if t >= dp["cmd"].times[0] - 0.35:
                b = dp
            cmd = b["cmd"]
            s = cmd.text[:cmd.n(t)]
            self.txt(d, g, g.x(0), ys[0], "> " + s, BRIGHT)
            if t < cmd.end + 0.08 or (t >= b["run_end"] and blink(t - b["run_end"])):
                self.cursor(d, g, g.x(2 + len(s)), ys[0])
            if t >= b["run0"]:
                e = min(b["t_real"], (t - b["run0"]) * b["kfac"])
                fim = t >= b["run_end"]
                extra = f"  (x{b['kfac']:.0f} acelerado)" if b["kfac"] > 1.05 else ""
                self.txt(d, g, g.x(2), ys[1], "tempo " + fmt_cron(e) + extra, BRIGHT if not fim else NORM)
                nb = 20 if fim else int(20 * e / b["t_real"])
                self.txt(d, g, g.x(2), ys[2], "[" + "#" * nb + "." * (20 - nb) + "]", NORM)
                if fim:
                    lv = 1.25 if t - b["run_end"] < 0.08 else BRIGHT
                    self.txt(d, g, g.x(2), ys[3], "-> " + fmt_t(b["t_real"]), lv)
            return
        l1, l2, fx = pl["placar"]                               # o placar
        self.txt(d, g, g.x(0), ys[0], l1.text[:l1.n(t)], NORM)
        self.txt(d, g, g.x(0), ys[1], l2.text[:l2.n(t)], NORM)
        lv = 1.25 if 0 <= t - pl["res_t"] < 0.08 else BRIGHT
        self.txt(d, g, g.x(0), ys[2], fx.text[:fx.n(t)], lv)
        if lc is not None and t >= lc["cmd"].times[0] - 0.2:
            c = lc["cmd"]
            sl = c.text[:c.n(t)]
            self.txt(d, g, g.x(0), ys[3], "> " + sl, NORM)
            if t < c.end + 0.08 or blink(t - c.end):
                self.cursor(d, g, g.x(2 + len(sl)), ys[3], NORM)

    # ---------- áudio
    def audio_digitacao(self, m, fo, ticks):
        for kind, sp in self.tl["code"]:
            if kind == "titulo":
                for t in sp.times[:3]:
                    m.add(t, fo.key(), 0.12)
                ticks(sp.times[3:], 0.03, 0.04, sp.text[3:])
            elif sp.times:
                ticks(sp.times, 0.024, 0.05, sp.text)
        for L in LETTERS:
            sp = self.tl["opts"][L]
            m.add(sp.times[0], fo.key(), 0.12)
            ticks(sp.times[3:], 0.03, 0.04, sp.text[3:])

    def audio_blocos(self, m, fo):
        def teclas(sp, g=0.13, enter=True):
            for i, t in enumerate(sp.times):
                m.add(t, fo.key(), g if sp.text[i] != " " else g * 0.6)
            if enter:
                m.add(sp.end + 0.08, fo.key(True), 0.17)
        for b in self.tl["blocks"]:
            k = b["L"]
            if b["sweep"]:
                relay_degauss(m, b["T"], degauss=False)
            if k in ("antes", "depois"):
                teclas(b["cmd"])
                # o cronômetro andando: ticks finos a ~12 Hz e o "processando"
                tt = b["run0"]
                while tt < b["run_end"] - 0.02:
                    m.add(tt, fo.tick(), 0.03)
                    tt += 0.083
                if b["run_end"] - b["run0"] > 0.2:
                    compute_blips(m, b["run0"], b["run_end"] - 0.05, int(b["T"]))
                nn = int(0.2 * SR)
                env_ = np.exp(-np.arange(nn) / SR / 0.06)
                f = 130.8 if k == "antes" else 1760.0                 # lenta: grave; rápida: aguda
                sq = signal.sosfilt(lp(2500), polyblep_square(np.full(nn, f))) * env_
                m.add(b["run_end"], sq, 0.07 if k == "antes" else 0.04, send=0.2)
            elif k == "placar":
                for sp in b["placar"]:
                    for i, t in enumerate(sp.times):
                        if sp.text[i] != " " and i % 2 == 0:
                            m.add(t, fo.tick(), 0.05)
                pass_chord(m, b["res_t"], SCENE3_T - b["res_t"])
                for j in range(5):
                    m.add(b["res_t"] + 0.02 + j * 0.018, fo.tick(), 0.05)
            elif k == "licao":
                teclas(b["cmd"], 0.10, enter=False)


def nova_cena(font_path):
    return {"bug_hunt": SceneBug, "saida_misteriosa": SceneSaida,
            "antes_depois": SceneTurbo}.get(FORMATO, Scene)(font_path)


# =============================================================================
# 5. PÓS-PROCESSAMENTO CRT P3 (luminância -> cor do fósforo)
# =============================================================================
RAMP = [(0.000, "#050301"), (0.035, "#0A0602"), (0.300, "#6E4008"), (0.620, "#EB9814"),
        (0.800, "#FFB82E"), (1.000, "#FFD866"), (1.500, "#FFF4CC"), (1.600, "#FFF8E0")]
LUT_N, LUT_MAX = 1024, 1.6


def hex2rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


class CRT:
    def __init__(self, fx=None):
        self.events = fx or dict(jolts=[], sweeps=[], surges=[])
        xs = np.linspace(0, LUT_MAX, LUT_N)
        pos = [p for p, _ in RAMP]
        cols = np.array([hex2rgb(c) for _, c in RAMP], float)
        self.lut = np.stack([np.interp(xs, pos, cols[:, i]) for i in range(3)], 1).round().astype(np.uint8)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        # curvatura (barril leve): mapa bilinear pré-calculado
        u = (xx + 0.5) / W * 2 - 1
        v = (yy + 0.5) / H * 2 - 1
        r2 = (u * 0.9) ** 2 + (v * 1.0) ** 2
        k = 0.030
        sx = ((u * (1 + k * r2)) + 1) * W / 2 - 0.5
        sy = ((v * (1 + k * r2)) + 1) * H / 2 - 0.5
        x0, y0 = np.floor(sx).astype(np.int32), np.floor(sy).astype(np.int32)
        self.fx, self.fy = (sx - x0).astype(np.float32), (sy - y0).astype(np.float32)
        valid = (x0 >= 0) & (y0 >= 0) & (x0 + 1 < W) & (y0 + 1 < H)
        x0c, y0c = np.clip(x0, 0, W - 2), np.clip(y0, 0, H - 2)
        self.i00 = (y0c * W + x0c).ravel()
        self.valid = valid.astype(np.float32)
        # máscara arredondada do tubo + vinheta
        rad, soft = 78.0, 5.0
        dx = np.maximum(np.maximum(rad - xx, xx - (W - 1 - rad)), 0)
        dy = np.maximum(np.maximum(rad - yy, yy - (H - 1 - rad)), 0)
        dist = np.sqrt(dx ** 2 + dy ** 2) - rad
        mask = np.clip(-dist / soft, 0, 1)
        vig = 1.0 - 0.38 * np.clip(r2 / 1.8, 0, 1) ** 1.6
        self.mul = (mask * vig * self.valid).astype(np.float32)
        # reflexo leve no vidro
        self.yy_col = np.arange(H, dtype=np.float32)[:, None]
        self.glass = (0.035 + 0.020 * np.exp(-(((xx - 260) / 380) ** 2 + ((yy - 430) / 560) ** 2))).astype(np.float32)
        rng = np.random.default_rng(3)
        self.noise = [rng.normal(0, 0.009, (H, W)).astype(np.float32) for _ in range(6)]
        self.prev = None

    def warp(self, a):
        f = a.ravel()
        i = self.i00
        fx, fy = self.fx, self.fy
        top = f[i] * (1 - fx.ravel()) + f[i + 1] * fx.ravel()
        bot = f[i + W] * (1 - fx.ravel()) + f[i + W + 1] * fx.ravel()
        return (top * (1 - fy.ravel()) + bot * fy.ravel()).reshape(H, W)

    def process(self, img_l, fi):
        base = np.asarray(img_l, dtype=np.float32) * (1.0 / 255.0)
        # afterglow: decaimento exponencial do fósforo, tau = 0.1 s
        t = fi / FPS
        if self.prev is not None:
            # com a câmera em movimento o rastro é curto (um eco fraco), senão a página
            # inteira empilha cópias e vira borrão
            tau = 0.022 if any(a <= t < b for a, b in self.events.get("moving", [])) else TAU
            base = np.maximum(base, self.prev * math.exp(-1.0 / (FPS * tau)))
        self.prev = base
        lum = self.warp(base)
        # tremida horizontal (desvio de sincronismo) no FALHOU
        for tj in self.events["jolts"]:
            age = t - tj
            if 0 <= age < JOLT_DUR:
                amp = JOLT_PX * math.exp(-age / 0.09)
                yy = np.arange(H)
                dx = np.round(amp * np.sin(2 * np.pi * (yy / H * 5 + age * 18))).astype(np.int32)
                cols = np.clip(np.arange(W)[None, :] - dx[:, None], 0, W - 1)
                lum = np.take_along_axis(lum, cols, axis=1) * (0.88 + 0.12 * min(1, age / JOLT_DUR))
        bloom_gain = 1.0
        for ts in self.events["surges"]:
            age = t - ts
            if 0 <= age < SURGE_DUR:
                bloom_gain += 1.3 * math.exp(-age / 0.25)
        # bloom em meia-resolução/4, só sobre o que passa do limiar
        small = np.maximum(lum - 0.22, 0).reshape(H // 4, 4, W // 4, 4).mean(axis=(1, 3))
        bl = 0.55 * gaussian_filter(small, 1.4) + 0.42 * gaussian_filter(small, 7.0)
        bl_up = np.asarray(Image.fromarray(bl.astype(np.float32), "F").resize((W, H), Image.BILINEAR))
        lum = lum + bl_up * bloom_gain + self.glass + self.noise[fi % len(self.noise)]
        # varredura do feixe: faixa clara descendo pela tela (troca de bloco / PASSOU)
        for ts in self.events["sweeps"]:
            age = t - ts
            if 0 <= age < SWEEP_DUR:
                yb = -120 + (H + 240) * age / SWEEP_DUR
                band = np.exp(-((self.yy_col - yb) / 55.0) ** 2).astype(np.float32)
                lum = lum * (1 + 0.55 * band) + 0.05 * band
        # scanlines (mais finas onde está mais claro)
        sl = lum[2::3]
        sl *= 0.58 + 0.32 * np.minimum(sl, 1.0)
        lum[1::3] *= 0.94
        # flicker ~1 %, vinheta e máscara do tubo
        flick = 1.0 + 0.006 * math.sin(2 * math.pi * 9.7 * fi / FPS) + 0.004 * math.sin(fi * 12.9898)
        lum *= self.mul * flick
        idx = np.clip(lum * ((LUT_N - 1) / LUT_MAX), 0, LUT_N - 1).astype(np.int32)
        return self.lut[idx]


# =============================================================================
# 6. RENDERIZAÇÃO EM PARALELO (segmentos -> concat)
# =============================================================================
def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        p = shutil.which("ffmpeg")
        if not p:
            sys.exit("ffmpeg não encontrado. Instale: pip install imageio[ffmpeg]")
        return p


WARMUP = 45   # frames de aquecimento do afterglow em cada segmento


def render_segment(args):
    font_path, f0, f1, path, ff = args
    scene = nova_cena(font_path)
    crt = CRT(scene.fx)
    cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
           "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-g", str(FPS * 2), path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(max(0, f0 - WARMUP), f1):
        rgb = crt.process(scene.draw(fi / FPS), fi)
        if fi >= f0:
            p.stdin.write(rgb.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg falhou no segmento " + path)
    return path


def stills_auto(scene):
    """Os frames da conferência padrão: abertura, contagem, meio de cada zoom, trace,
    logo após cada FALHOU/PASSOU, a transformação e o final."""
    tl = scene.tl
    ts = [1.0, tl["header"][-1][0].end - 0.05, sum(tl["count"]) / 2]
    for b in tl["blocks"]:
        ts += [(a + e) / 2 for (a, e, *_) in b["segs"]]
        if b.get("edit"):                                   # bug hunt: a linha sendo redigitada
            ts.append((b["edit"]["typed"].times[0] + b["edit"]["typed"].end) / 2)
        ts += b.get("extra_stills", [])
        res_t = b.get("res_t")
        if b["tr_t"]:
            ts.append(b["tr_t"][-1] + 0.15 if res_t is None else min(res_t - 0.1, b["tr_t"][-1] + 0.15))
        if res_t is not None:
            ts.append(res_t + (0.25 if b["ok"] else 0.08))
    ts += [SCENE3_T + 0.25, SCENE3_T + 1.2, SCENE3_T + 2.2, FLIP_T0 + FLIP_DUR / 2,
           scene.tl["name"].end + 0.2, DUR - 0.3]
    return [round(t, 2) for t in ts]


def render_stills(font_path, times, outdir=None):
    outdir = outdir or os.path.join(SAIDA, "stills")
    os.makedirs(outdir, exist_ok=True)
    scene = nova_cena(font_path)
    crt = CRT(scene.fx)
    if times == "auto":
        times = stills_auto(scene)
        print("stills automáticos:", ", ".join(f"{t:.2f}" for t in times))
    thumbs = []
    for t in times:
        fi = int(round(t * FPS))
        crt.prev = None
        for fj in range(max(0, fi - WARMUP), fi + 1):
            rgb = crt.process(scene.draw(fj / FPS), fj)
        out = os.path.join(outdir, f"still_{t:05.2f}s.png")
        Image.fromarray(rgb).save(out)
        print("  ", out)
        thumbs.append((t, Image.fromarray(rgb).resize((W // 4, H // 4), Image.LANCZOS)))
    # folha de conferência: todos os stills numa imagem só, com o tempo de cada um
    if len(thumbs) > 1:
        cols = min(6, len(thumbs))
        rows = math.ceil(len(thumbs) / cols)
        tw, th = W // 4, H // 4
        sheet = Image.new("RGB", (cols * tw, rows * (th + 26)), (20, 12, 4))
        d = ImageDraw.Draw(sheet)
        lab = ImageFont.truetype(font_path, 22)
        for k, (t, im) in enumerate(thumbs):
            x, y = (k % cols) * tw, (k // cols) * (th + 26)
            sheet.paste(im, (x, y + 26))
            d.text((x + 8, y + 2), f"{t:.2f}s", font=lab, fill=(255, 216, 102))
        out = os.path.join(SAIDA, "folha_conferencia.png")
        sheet.save(out)
        print("   folha:", out)


# =============================================================================
# 7. ÁUDIO SINTETIZADO (sem voz)
# =============================================================================
def bp(lo, hi, order=2):
    return signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos")


def lp(fc, order=2):
    return signal.butter(order, fc, btype="low", fs=SR, output="sos")


def hp(fc, order=2):
    return signal.butter(order, fc, btype="high", fs=SR, output="sos")


def polyblep_saw(freq):
    dt = np.asarray(freq, np.float64) / SR
    ph = np.cumsum(dt) % 1.0
    y = 2 * ph - 1
    m = ph < dt
    tt = ph[m] / dt[m]
    y[m] -= tt + tt - tt * tt - 1
    m = ph > 1 - dt
    tt = (ph[m] - 1) / dt[m]
    y[m] -= tt * tt + tt + tt + 1
    return y


def polyblep_square(freq):
    dt = np.asarray(freq, np.float64) / SR
    ph = np.cumsum(dt) % 1.0

    def blep(p):
        y = np.zeros_like(p)
        m = p < dt
        tt = p[m] / dt[m]
        y[m] = tt + tt - tt * tt - 1
        m = p > 1 - dt
        tt = (p[m] - 1) / dt[m]
        y[m] = tt * tt + tt + tt + 1
        return y
    y = np.where(ph < 0.5, 1.0, -1.0)
    return y + blep(ph) - blep((ph + 0.5) % 1.0)


def wow(n, rate=0.37, cents=4.0, seed=0):
    t = np.arange(n) / SR
    return 2 ** ((cents * np.sin(2 * np.pi * rate * t + seed)) / 1200.0)


def ladder(x, fc, res=0.6, block=256):
    """Passa-baixas ressonante de 4 polos (2 biquads em cascata) com cutoff móvel."""
    y = np.empty_like(x)
    zi1 = np.zeros(2)
    zi2 = np.zeros(2)
    q = 0.707 + res * 2.5
    for s in range(0, len(x), block):
        e = min(len(x), s + block)
        f = float(np.clip(fc[(s + e) // 2], 30, SR * 0.45))
        w0 = 2 * np.pi * f / SR
        al = np.sin(w0) / (2 * q)
        cw = np.cos(w0)
        b = np.array([(1 - cw) / 2, 1 - cw, (1 - cw) / 2]) / (1 + al)
        a = np.array([1, -2 * cw / (1 + al), (1 - al) / (1 + al)])
        blk, zi1 = signal.lfilter(b, a, x[s:e], zi=zi1)
        y[s:e], zi2 = signal.lfilter(b, a, blk, zi=zi2)
    return y


class Mixer:
    def __init__(self):
        n = int(DUR * SR)
        self.dry = np.zeros(n)
        self.wet = np.zeros(n)      # vai para o reverb
        self.post = np.zeros(n)     # end card (fora do corte do clear screen)
        self.n = n

    def add(self, t, sig, gain=1.0, send=0.0, bus="dry"):
        i = int(round(t * SR))
        if i >= self.n or i + len(sig) <= 0:
            return
        j0 = max(0, -i)
        i = max(0, i)
        seg = sig[j0:j0 + self.n - i] * gain
        getattr(self, bus)[i:i + len(seg)] += seg
        if send > 0:
            self.wet[i:i + len(seg)] += seg * send


def env(n, a=0.002, r=0.05):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)


class Foley:
    def __init__(self, seed=11):
        self.rng = np.random.default_rng(seed)
        self.keys = [self._key(False) for _ in range(12)]
        self.heavy = [self._key(True) for _ in range(3)]
        self.ticks = [self._tick() for _ in range(10)]
        self.parts = [self._particle() for _ in range(10)]

    def _key(self, heavy):
        r, n = self.rng, int(0.09 * SR)
        t = np.arange(n) / SR
        click = signal.sosfilt(bp(1800, 7000), r.standard_normal(n)) * np.exp(-t / 0.0022)
        ping = np.sin(2 * np.pi * r.uniform(2300, 3300) * t) * np.exp(-t / 0.010) * 0.22
        thock_f = 120 if heavy else r.uniform(150, 210)
        thock = np.sin(2 * np.pi * thock_f * t) * np.exp(-t / (0.028 if heavy else 0.016)) * (0.9 if heavy else 0.5)
        rel = np.zeros(n)
        k = int(r.uniform(0.035, 0.05) * SR)
        rel[k:] = (signal.sosfilt(bp(2500, 8000), r.standard_normal(n - k)) * np.exp(-np.arange(n - k) / SR / 0.0015)) * 0.35
        s = click * 0.9 + ping + thock + rel
        return s / np.max(np.abs(s))

    def _tick(self):
        r, n = self.rng, int(0.02 * SR)
        t = np.arange(n) / SR
        s = signal.sosfilt(hp(3000), r.standard_normal(n)) * np.exp(-t / 0.0012)
        s += np.sin(2 * np.pi * r.uniform(3800, 4600) * t) * np.exp(-t / 0.003) * 0.3
        return s / np.max(np.abs(s))

    def _particle(self):
        r, n = self.rng, int(0.012 * SR)
        t = np.arange(n) / SR
        s = np.sin(2 * np.pi * r.uniform(6000, 9500) * t) * env(n, 0.0004, 0.0025)
        return s

    def key(self, heavy=False):
        return (self.heavy if heavy else self.keys)[self.rng.integers(0, 3 if heavy else 12)]

    def tick(self):
        return self.ticks[self.rng.integers(0, 10)]

    def particle(self):
        return self.parts[self.rng.integers(0, 10)]


def relay_degauss(m, t, degauss=True):
    rng = np.random.default_rng(5)
    n = int(0.03 * SR)
    tt = np.arange(n) / SR
    click = signal.sosfilt(bp(800, 5000), rng.standard_normal(n)) * np.exp(-tt / 0.003)
    m.add(t, click / np.max(np.abs(click)), 0.45)
    if degauss:
        n = int(1.1 * SR)
        tt = np.arange(n) / SR
        hum = sum(np.sin(2 * np.pi * 60 * h * tt) / h for h in (1, 2, 3, 5))
        thump = np.sin(2 * np.pi * 48 * tt) * np.exp(-tt / 0.06)
        e = np.exp(-tt / 0.35) * np.minimum(1, tt / 0.01)
        m.add(t + 0.01, hum * e * 0.12 + thump * 0.3, 1.0)


def error_beep(m, t):
    n = int(0.42 * SR)
    tt = np.arange(n) / SR
    sq = polyblep_square(np.full(n, 174.6))
    gate = ((tt < 0.15) | ((tt > 0.21) & (tt < 0.38))).astype(float)
    gate = signal.sosfilt(lp(120, 1), gate)
    s = signal.sosfilt(lp(2200), sq) * gate
    s += np.sin(2 * np.pi * 55 * tt) * np.exp(-tt / 0.08) * 0.6
    m.add(t, s, 0.11, send=0.15)


def pass_chord(m, t, hold):
    n = int((hold + 1.6) * SR)
    tt = np.arange(n) / SR
    sig = np.zeros(n)
    for f in (146.83, 293.66, 369.99, 440.0, 587.33):          # Ré maior (o único acorde maior)
        for det in (-5, 5):
            sig += polyblep_saw(f * 2 ** (det / 1200) * wow(n, 0.3, 3, f)) * 0.18
    fc = 500 + 3800 * np.exp(-tt / 0.6) * np.minimum(1, tt / 0.05) + 600
    sig = ladder(sig, fc, 0.35)
    e = np.minimum(1, tt / 0.012) * np.where(tt < hold, 1.0 - 0.45 * np.minimum(1, tt / 0.8),
                                              0.55 * np.exp(-(tt - hold) / 0.35))
    m.add(t, sig * e, 0.20, send=0.45)
    nb = int(0.25 * SR)
    tb = np.arange(nb) / SR
    bel = signal.sosfilt(lp(4000), polyblep_square(np.full(nb, 1174.66))) * env(nb, 0.002, 0.07)
    m.add(t, bel, 0.07, send=0.3)


def compute_blips(m, t0, t1, seed):
    r = np.random.default_rng(seed)
    t = t0
    while t < t1 - 0.03:
        f = r.choice([880, 1046.5, 1318.5, 1567.98, 1760, 2093])
        n = int(0.028 * SR)
        s = signal.sosfilt(lp(3500), polyblep_square(np.full(n, f))) * env(n, 0.001, 0.012)
        m.add(t, s, 0.030, send=0.1)
        t += 0.065


def whoosh(m, t, up=True, dur=0.5):
    """Sopro de câmera: ruído com filtro varrendo (sobe no push-in, desce no pull-out)."""
    n = int(dur * SR)
    tt = np.arange(n) / SR
    u = tt / dur
    fc = 300 + 3000 * (u if up else 1 - u) ** 1.5
    s = ladder(np.random.default_rng(int(t * 100)).standard_normal(n), fc, 0.6)
    s *= np.sin(np.pi * u) ** 2
    glide = np.sin(2 * np.pi * np.cumsum(90 * 2 ** ((u if up else 1 - u) * 1.2)) / SR) * np.sin(np.pi * u) ** 2
    m.add(t, s * 0.05 + glide * 0.05, 1.0, send=0.35)


def lock_blip(m, t):
    """Trava no alvo: bip curto de dois tons."""
    for k, f in enumerate((1318.5, 1760.0)):
        n = int(0.045 * SR)
        s = signal.sosfilt(lp(4000), polyblep_square(np.full(n, f))) * env(n, 0.001, 0.015)
        m.add(t + k * 0.05, s, 0.035, send=0.2)


def crackle(m, t, dur=0.32, seed=3):
    """Estática de sincronismo perdido (acompanha a tremida do FALHOU)."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    tt = np.arange(n) / SR
    gate = (r.random(n // 240 + 1) < 0.45).repeat(240)[:n]
    s = signal.sosfilt(bp(900, 6000), r.standard_normal(n)) * gate * np.exp(-tt / 0.1)
    s += np.sin(2 * np.pi * 50 * tt) * np.exp(-tt / 0.08) * 0.5
    m.add(t, s, 0.07)


def beam_zip(m, t):
    n = int(0.16 * SR)
    tt = np.arange(n) / SR
    s = signal.sosfilt(bp(3500, 9000), np.random.default_rng(int(t * 7)).standard_normal(n))
    m.add(t, s * np.sin(np.pi * tt / 0.16) ** 2, 0.018)


def reverb(x, seconds=2.6, decay=0.55, seed=9):
    r = np.random.default_rng(seed)
    n = int(seconds * SR)
    tt = np.arange(n) / SR
    out = []
    for ch in range(2):
        ir = r.standard_normal(n) * np.exp(-tt / decay)
        ir = signal.sosfilt(lp(5500), ir)
        ir[: int(0.018 * SR)] = 0
        ir /= np.sqrt(np.sum(ir ** 2))
        out.append(signal.fftconvolve(x, ir)[: len(x)])
    return np.stack(out, 1)


def loudness_lufs(st):
    b1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
    a1 = [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    y = signal.lfilter(b2, a2, signal.lfilter(b1, a1, st, axis=0), axis=0)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    ms = np.array([np.sum(np.mean(y[i:i + blk] ** 2, axis=0)) for i in range(0, len(y) - blk, hop)])
    ms = ms[ms > 0]
    lk = -0.691 + 10 * np.log10(ms)
    g = ms[lk > -70]
    if len(g) == 0:
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(g)) - 10
    g = g[(-0.691 + 10 * np.log10(g)) > rel]
    return -0.691 + 10 * np.log10(np.mean(g))


def build_audio(scene, path, target_lufs=-21.0):
    tl = scene.tl
    m, fo = Mixer(), Foley()
    n = m.n
    tt = np.arange(n) / SR

    # --- room tone: hum 60 Hz + harmônicos, ventoinha, flyback bem baixo
    hum = 0.0035 * np.sin(2 * np.pi * 60 * tt) + 0.0022 * np.sin(2 * np.pi * 120 * tt) + 0.0009 * np.sin(2 * np.pi * 180 * tt)
    fan = signal.sosfilt(lp(500), np.random.default_rng(1).standard_normal(n)) * 0.0040
    fly = 0.0005 * np.sin(2 * np.pi * 15734 * tt)
    room = (hum + fan + fly) * np.minimum(1, tt / 0.3)
    m.dry += room

    # --- drone sub-grave (A1) com wow de fita, bem discreto
    fdr = 55.0 * wow(n, 0.21, 5, 1)
    drone = polyblep_saw(fdr) * 0.5 + np.sin(2 * np.pi * np.cumsum(fdr) / SR) * 0.8
    drone = ladder(drone, 180 + 90 * np.sin(2 * np.pi * 0.07 * tt) ** 2, 0.4)
    m.add(0.0, drone * np.minimum(1, tt / 3.0), 0.035, send=0.2)

    # --- liga o CRT
    relay_degauss(m, 0.0)

    # --- cabeçalho e opções: ticks de teletipo (limitados a 1 a cada 22 ms)
    def ticks(times, gap=0.022, gain=0.07, text=None):
        last = -1
        for i, t in enumerate(times):
            if text is not None and text[i] == " ":
                continue
            if t - last >= gap:
                m.add(t, fo.tick(), gain * (0.8 + 0.4 * fo.rng.random()))
                last = t
    for sp, _ in tl["header"]:
        ticks(sp.times, text=sp.text)
    scene.audio_digitacao(m, fo, ticks)

    # --- pulso de contagem: "pausa e escolhe"
    c_end = tl["count"][1]
    for k in range(14):
        t = c_end - 6.5 + k * 0.5
        if t >= c_end - 0.1:
            break
        nn = int(0.12 * SR)
        s = signal.sosfilt(lp(700), polyblep_square(np.full(nn, 110.0))) * env(nn, 0.002, 0.04)
        m.add(t, s, 0.05 + 0.004 * k, send=0.15)

    scene.audio_blocos(m, fo)

    # --- dinâmica: câmera, alvo, trace, tremida, varredura, contagem
    fxs = scene.fx
    for (tz, dirz) in fxs["zooms"]:
        whoosh(m, tz, up=dirz > 0)
    for ta in fxs["arrivals"]:
        lock_blip(m, ta)
    for tj in fxs["jolts"]:
        crackle(m, tj, seed=int(tj * 10))
    for ts in fxs["sweeps"]:
        beam_zip(m, ts)
    for b in tl["blocks"]:
        for tf in b["tr_t"]:
            m.add(tf, fo.tick(), 0.09)
            nn = int(0.03 * SR)
            bl = signal.sosfilt(lp(3000), polyblep_square(np.full(nn, 660.0))) * env(nn, 0.001, 0.01)
            m.add(tf, bl, 0.03)
    c0, c1 = tl["count"]
    sec = math.ceil(c1 - c0)
    for kk in range(sec):
        tc = c1 - (sec - kk)
        if tc >= c0:
            m.add(tc, fo.key(True), 0.10)

    # --- LOG: cliques suaves
    last = -1
    for lg in tl["logs"]:
        for sp in lg["lines"]:
            for i, t in enumerate(sp.times):
                if sp.text[i] != " " and t - last >= 0.036:
                    m.add(t, fo.key(), 0.045)
                    last = t

    # --- 52 s: corte seco de tudo (inclusive caudas de reverb) e quase-silêncio
    #     antes da transformação; o relé marca o congelamento da tela
    relay_degauss(m, SCENE3_T, degauss=False)

    # --- END CARD: pad Am9 + arpejo crescendo + ticks do ícone
    t0 = SCENE3_T + 0.35
    ne = int((DUR - t0) * SR)
    te = np.arange(ne) / SR
    pad = np.zeros(ne)
    for f in (110.0, 164.81, 196.0, 246.94, 261.63):
        for det in (-7, 0, 7):
            pad += polyblep_saw(f * 2 ** (det / 1200) * wow(ne, 0.33, 4, f + det)) * 0.12
    pad = ladder(pad, 260 + 2100 * np.clip(te / 4.5, 0, 1) ** 1.5, 0.45)
    fade = np.minimum(1, te / 1.8) * np.clip((DUR - 0.05 - (t0 + te)) / 1.6, 0, 1)
    end = pad * fade * 0.16
    notes = [220.0, 261.63, 329.63, 392.0, 493.88, 523.25]
    step = 0.15
    k = 0
    while t0 + k * step < DUR - 1.4:
        tk = k * step
        avail = 2 + int(min(4, tk / 0.8))                         # o arpejo cresce com a imagem
        f = notes[[0, 2, 1, 3, 4, 2, 5, 3][k % 8] % avail]
        nn = int(0.3 * SR)
        tp = np.arange(nn) / SR
        pl = polyblep_saw(np.full(nn, f)) * 0.6 + polyblep_square(np.full(nn, f * 0.5)) * 0.3
        pl = ladder(pl, 300 + 3200 * np.exp(-tp / 0.05), 0.5) * env(nn, 0.002, 0.11)
        i0 = int(tk * SR)
        seg = pl[: ne - i0] * 0.09 * (0.85 if k % 2 else 1.0) * np.clip((DUR - 0.05 - (t0 + tk)) / 1.6, 0, 1)
        end[i0:i0 + len(seg)] += seg
        k += 1
    endm = Mixer()
    endm.add(t0, end, 1.0, send=0.55)
    last = -1
    for (r, c, ch, ta) in tl["icon"]:
        if ta - last >= 0.013:
            endm.add(ta, fo.particle(), 0.10 * (0.6 + 0.6 * fo.rng.random()))
            last = ta
    for t in tl["name"].times:
        endm.add(t, fo.key(), 0.13)
    for i, t in enumerate(tl["cta"].times):
        endm.add(t, fo.key(), 0.10 if tl["cta"].text[i] != " " else 0.06)
    endm.dry += room * (tt >= SCENE3_T + 0.3)
    # sopro de ruído com filtro subindo durante o voo das letras
    ma, mb = tl["morph"]
    nw = int((mb - ma + 0.6) * SR)
    tw = np.arange(nw) / SR
    prog = np.clip(tw / (mb - ma), 0, 1)
    sweep = ladder(np.random.default_rng(21).standard_normal(nw), 250 + 4200 * prog ** 1.7, 0.55)
    sweep *= np.sin(np.pi * np.clip(tw / (mb - ma + 0.6), 0, 1)) ** 1.5
    endm.add(ma, sweep, 0.045, send=0.5)
    # descarga das tags inversas: estalo grave curto
    nd = int(0.25 * SR)
    td = np.arange(nd) / SR
    endm.add(SCENE3_T + 0.02, np.sin(2 * np.pi * 70 * td) * np.exp(-td / 0.05), 0.12, send=0.2)
    # onda binária: ticks de teletipo
    last = -1
    for tf in tl.get("flip", []):
        if tf - last >= 0.016:
            endm.add(tf, fo.tick(), 0.05)
            last = tf

    # --- mixagem final
    cut = (tt < SCENE3_T + 0.004).astype(float)                   # corte digital no clear screen
    pre = np.stack([m.dry, m.dry], 1) + reverb(m.wet) * 0.6
    pre *= cut[:, None]
    post = np.stack([endm.dry, endm.dry], 1) + reverb(endm.wet, 3.2, 0.8, 4) * 0.7
    mix = pre + post
    mix[: int(0.005 * SR)] *= np.linspace(0, 1, int(0.005 * SR))[:, None]
    lufs = loudness_lufs(mix)
    mix *= 10 ** ((target_lufs - lufs) / 20)
    mix = np.tanh(mix * 1.1) / 1.1                                # limitador suave
    peak = np.max(np.abs(mix))
    if peak > 0.89:
        mix *= 0.89 / peak
    print(f"  loudness da trilha: {loudness_lufs(mix):.1f} LUFS (alvo {target_lufs})")
    wavfile.write(path, SR, (mix * 32767).astype(np.int16))
    return mix


def load_narration(path):
    """Lê a voz (qualquer taxa, mono/estéreo) e encaixa os trechos de NARRACAO na linha do tempo."""
    sr, x = wavfile.read(path)
    if x.dtype == np.int16:
        x = x / 32768.0
    elif x.dtype == np.int32:
        x = x / 2147483648.0
    elif x.dtype == np.uint8:
        x = (x - 128) / 128.0
    x = np.asarray(x, np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    g = math.gcd(int(sr), SR)
    x = signal.resample_poly(x, SR // g, int(sr) // g)
    out = np.zeros(int(DUR * SR))
    nf = int(0.012 * SR)
    for a, b, dst in NARRACAO:
        seg = x[int(a * SR):int(b * SR)].copy()
        seg[:nf] *= np.linspace(0, 1, nf)
        seg[-nf:] *= np.linspace(1, 0, nf)
        i = int(round(dst * SR))
        seg = seg[: len(out) - i]
        out[i:i + len(seg)] += seg
    return out


def mix_voice(bed, voice, path, voice_lufs=-16.0, master_lufs=-14.0, duck_db=-8.0):
    """Voz por cima da trilha: trilha abaixada ~8 dB enquanto ela fala, master em -14 LUFS."""
    from scipy.ndimage import maximum_filter1d
    v = signal.sosfilt(hp(80), voice)
    v *= 10 ** ((voice_lufs - loudness_lufs(np.stack([v, v], 1))) / 20)
    env = maximum_filter1d(np.abs(v), size=int(0.06 * SR))
    env = signal.sosfiltfilt(lp(3.0, 2), env)
    ref = np.percentile(env[env > 1e-3], 40) if np.any(env > 1e-3) else 1.0
    act = np.clip(env / ref, 0, 1)
    duck = 10 ** (duck_db * act / 20)
    mix = bed * duck[:, None] + v[:, None]
    mix *= 10 ** ((master_lufs - loudness_lufs(mix)) / 20)
    mix = np.tanh(mix * 1.05) / 1.05
    peak = np.max(np.abs(mix))
    if peak > 0.89:
        mix *= 0.89 / peak
    print(f"  loudness com narração: {loudness_lufs(mix):.1f} LUFS")
    wavfile.write(path, SR, (mix * 32767).astype(np.int16))


# =============================================================================
# 8. TESTE DAS OPÇÕES E CHECAGEM DA SAFE ZONE
# =============================================================================
def testar_bug(n_aleatorios=5000):
    """Bug hunt: monta a função da tela (com o bug) e a corrigida (a linha BUG trocada
    pela correção). A corrigida passa em tudo; a com bug falha no TESTE mostrado, com
    a saída de `res`; a correção muda exatamente 1 linha."""
    import ast
    import copy
    import random
    nome = DEF.split("def ", 1)[1].split("(", 1)[0].strip()
    fix = list(CODIGO)
    fix[BUG["linha"] - 1] = BUG["correcao"]
    fns = {}
    for rot, corpo in (("bug", CODIGO), ("fix", fix)):
        ns = {}
        exec(compile(DEF + "\n" + "\n".join("    " + l for l in corpo), f"<{rot}>", "exec"), ns)
        fns[rot] = ns[nome]
    ref, gerar, confere = _C["referencia"], _C["gerar_caso"], _C.get("confere")
    rng = random.Random(42)
    casos = [tuple(c) for c in _C.get("CASOS_FIXOS", [])] + [tuple(gerar(rng)) for _ in range(n_aleatorios)]

    def roda(f, caso):
        try:
            return True, f(*copy.deepcopy(caso))
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def passa(r, caso):
        ok, val = r
        return ok and (confere(val, caso) if confere else val == ref(*copy.deepcopy(caso)))

    ok_geral = True
    f_fix = sum(not passa(roda(fns["fix"], c), c) for c in casos)
    f_bug = sum(not passa(roda(fns["bug"], c), c) for c in casos)
    print(f"  corrigida: {f_fix}/{len(casos)} falhas" + ("   <-- ERRO" if f_fix else ""))
    print(f"  com bug:   {f_bug}/{len(casos)} falhas" + ("" if f_bug else "   <-- ERRO: o bug nunca aparece"))
    ok_geral &= f_fix == 0 and f_bug > 0
    call = ast.parse(TESTE["cmd"], mode="eval").body
    caso = tuple(ast.literal_eval(a) for a in call.args)
    r = roda(fns["bug"], caso)
    mostrado = "-> " + (repr(r[1]) if r[0] else r[1])
    esperado = repr(ref(*copy.deepcopy(caso)))
    linha = f"  teste: {TESTE['cmd']} {mostrado}  esperado {esperado}"
    if not (call.func.id == nome and not passa(r, caso) and TESTE["res"].startswith(mostrado)
            and TESTE["res"].rstrip().endswith(esperado) and passa(roda(fns["fix"], caso), caso)):
        ok_geral = False
        linha += f"   <-- ERRO (res na tela: {TESTE['res']!r}; o nome da função é {nome!r})"
    print(linha)
    for li, tok in SUSPEITAS:
        if tok not in CODIGO[li - 1]:
            ok_geral = False
            print(f"  <-- ERRO: suspeito {tok!r} não está na linha {li}")
    if BUG["trecho"] not in CODIGO[BUG["linha"] - 1]:
        ok_geral = False
        print(f"  <-- ERRO: trecho do bug {BUG['trecho']!r} não está na linha {BUG['linha']}")
    if BUG["linha"] in [li for li, _ in SUSPEITAS]:
        ok_geral = False
        print("  <-- ERRO: a linha do bug não pode ser suspeita inocentada")
    print("TESTE OK: a corrigida passa em tudo e o bug falha no teste mostrado." if ok_geral else "TESTE FALHOU.")
    return ok_geral


def _rodar_programa(linhas):
    """Executa o programa e devolve o que ele imprimiu (ou a exceção, como o Python mostra)."""
    import io
    import contextlib
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile("\n".join(linhas), "<programa>", "exec"), {"__name__": "__main__"})
    except Exception as e:
        buf.write(f"{type(e).__name__}: {e}")
    return buf.getvalue().rstrip("\n")


def testar_saida():
    """Saída misteriosa: o programa da tela imprime exatamente a opção correta; as outras 3
    são diferentes; a lição (linha corrigida) imprime a saída mostrada."""
    import warnings
    ok = True
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        real = _rodar_programa(CODIGO)
    print(f"  saída real: {real!r}")
    for L in LETTERS:
        igual = OPCOES[L] == real
        marca = "correta" if L == CORRETA else "errada"
        erro = (L == CORRETA) != igual
        ok &= not erro
        print(f"  {L} ({marca}): {OPCOES[L]!r}" + ("   <-- ERRO" if erro else ""))
    if LICAO:
        fix = list(CODIGO)
        fix[LICAO["linha"] - 1] = LICAO["correcao"]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            nova = _rodar_programa(fix)
        e = nova != LICAO["saida"]
        ok &= not e
        print(f"  lição: {LICAO['correcao']!r} -> {nova!r}" + (f"   <-- ERRO (tela: {LICAO['saida']!r})" if e else ""))
    for p in PASSOS:
        if p["trecho"] not in CODIGO[p["linha"] - 1]:
            ok = False
            print(f"  <-- ERRO: trecho {p['trecho']!r} não está na linha {p['linha']}")
    print("TESTE OK: o programa imprime a opção correta e só ela." if ok else "TESTE FALHOU.")
    return ok


MED_INI = "# >>> MEDIÇÃO (gerado por gerar_video_crt.py --medir; não editar à mão)"
MED_FIM = "# <<< MEDIÇÃO"


def _cronometra(corpo, repeticoes=3, alvo_min=0.25):
    """Melhor de N do tempo de UMA execução do corpo (depois do PREPARO, num namespace novo).
    Corpos rápidos são repetidos até somar `alvo_min` segundos, e o tempo é dividido."""
    import time
    code = compile("\n".join(corpo), "<corpo>", "exec")
    prep = compile("\n".join(PREPARO), "<preparo>", "exec")
    best = math.inf
    for _ in range(repeticoes):
        n = 1
        while True:
            ns = {}
            exec(prep, ns)
            t0 = time.perf_counter()
            for _ in range(n):
                exec(code, ns)
            dt = time.perf_counter() - t0
            if dt >= alvo_min or n >= 1 << 22:
                break
            n *= 4
        best = min(best, dt / n)
    return best


def medir_turbo():
    """Mede as duas versões NESTA máquina e grava MEDICAO no conteúdo (entre marcadores)."""
    import re
    import platform
    import datetime
    print("medindo ANTES ...")
    ta = _cronometra(ANTES)
    print(f"  antes:  {ta:.6f} s  ({fmt_t(ta)})")
    print("medindo DEPOIS ...")
    td = _cronometra(DEPOIS)
    print(f"  depois: {td:.6f} s  ({fmt_t(td)})")
    print(f"  razão:  {ta / td:.1f}x")
    cpu = platform.processor() or platform.machine()
    bloco = "\n".join([
        MED_INI,
        f"# Python {platform.python_version()} | {cpu} | {datetime.date.today().isoformat()} | melhor de 3",
        f"MEDICAO = dict(antes={ta:.6f}, depois={td:.8f})",
        MED_FIM])
    with open(CONTEUDO, encoding="utf-8") as f:
        s = f.read()
    if MED_INI in s:
        s = re.sub(re.escape(MED_INI) + r".*?" + re.escape(MED_FIM), lambda m: bloco, s, flags=re.S)
    else:
        s = s.rstrip() + "\n\n" + bloco + "\n"
    with open(CONTEUDO, "w", encoding="utf-8") as f:
        f.write(s)
    faixa = [L for L in LETTERS if OPCOES[L][0] <= ta / td < OPCOES[L][1]]
    print(f"gravado em {CONTEUDO}. A razão cai na faixa {faixa or '(nenhuma!)'}; CORRETA = {CORRETA}.")


def testar_turbo():
    """Antes e depois: as duas versões dão o mesmo resultado; a medição existe e a razão
    cai na faixa CORRETA (e só nela); os trechos do zoom estão nas linhas."""
    ok = True
    var = _C.get("RESULTADO", "n")
    res = {}
    for nome, corpo in (("antes", ANTES), ("depois", DEPOIS)):
        ns = {}
        exec("\n".join(PREPARO + corpo), ns)
        res[nome] = ns.get(var)
    igual = res["antes"] == res["depois"]
    ok &= igual
    print(f"  resultado ({var}): antes {res['antes']!r} | depois {res['depois']!r}" + ("" if igual else "   <-- ERRO"))
    if MEDICAO_FALTA:
        print("  <-- ERRO: sem MEDICAO; rode --medir")
        return False
    print(f"  medição: antes {fmt_t(MEDICAO['antes'])} | depois {fmt_t(MEDICAO['depois'])} | {RAZAO:.1f}x")
    faixas = [L for L in LETTERS if OPCOES[L][0] <= RAZAO < OPCOES[L][1]]
    if faixas != [CORRETA]:
        ok = False
        print(f"  <-- ERRO: a razão cai em {faixas}, mas CORRETA = {CORRETA}. Ajuste as faixas de OPCOES.")
    for L in LETTERS:
        print(f"  {L}: {OPCOES[L][2]:<18} [{OPCOES[L][0]}, {OPCOES[L][1]})" + ("   <- correta" if L == CORRETA else ""))
    for k, (n, trecho) in (("antes", FOCO_ANTES), ("depois", FOCO_DEPOIS)):
        if trecho not in turbo_linhas()[linha_turbo(k, n)][1]:
            ok = False
            print(f"  <-- ERRO: trecho {trecho!r} não está na linha {n} de {k.upper()}")
    print("TESTE OK: mesmo resultado, medição real e faixa certa." if ok else "TESTE FALHOU.")
    return ok


def testar(n_aleatorios=5000):
    if FORMATO == "antes_depois":
        return testar_turbo()
    if FORMATO == "bug_hunt":
        return testar_bug(n_aleatorios)
    if FORMATO == "saida_misteriosa":
        return testar_saida()
    """Monta as 4 funções a partir do código mostrado na tela e roda contra a referência
    do conteúdo. Só a correta pode passar em tudo; cada incorreta precisa falhar
    exatamente no `cmd` mostrado, com a saída de `res`."""
    import ast
    import copy
    import random
    ns = {}
    for L in LETTERS:
        src = f"def opcao_{L.lower()}({_C['ASSINATURA']}):\n" + "\n".join("    " + s for s in OPTIONS[L]["code"])
        exec(compile(src, f"<opção {L}>", "exec"), ns)
    ref, gerar, confere = _C["referencia"], _C["gerar_caso"], _C.get("confere")
    rng = random.Random(42)
    casos = [tuple(c) for c in _C.get("CASOS_FIXOS", [])] + [tuple(gerar(rng)) for _ in range(n_aleatorios)]

    def roda(f, caso):
        try:
            return True, f(*copy.deepcopy(caso))
        except Exception as e:
            return False, f"{type(e).__name__}: {e}"

    def passa(r, caso):
        ok, val = r
        if not ok:
            return False
        return confere(val, caso) if confere else val == ref(*copy.deepcopy(caso))

    tudo_ok = True
    for L in LETTERS:
        o, f = OPTIONS[L], ns[f"opcao_{L.lower()}"]
        falhas = sum(not passa(roda(f, c), c) for c in casos)
        linha = f"  {L} ({'correta' if o['ok'] else 'incorreta'}): {falhas}/{len(casos)} falhas"
        if o["ok"]:
            if falhas:
                tudo_ok = False
                linha += "   <-- ERRO: a correta falhou"
        else:
            call = ast.parse(o["cmd"], mode="eval").body
            caso = tuple(ast.literal_eval(a) for a in call.args)
            r = roda(f, caso)
            mostrado = "-> " + (repr(r[1]) if r[0] else r[1])
            esperado = repr(ref(*copy.deepcopy(caso)))
            cmd_ok = call.func.id == f"opcao_{L.lower()}"
            falha_ok = not passa(r, caso)
            res_ok = o["res"].startswith(mostrado) and o["res"].rstrip().endswith(esperado)
            linha += f"   {o['cmd']} {mostrado}  esperado {esperado}"
            if not (falhas and cmd_ok and falha_ok and res_ok):
                tudo_ok = False
                linha += f"   <-- ERRO (res na tela: {o['res']!r})"
        print(linha)
    print("TESTE OK: só a correta passa e cada incorreta falha no input mostrado." if tudo_ok else "TESTE FALHOU.")
    return tudo_ok


def checar_safe_zone(font_path, passo=4):
    """Nenhum pixel aceso fora de X 50..910 x Y 220..1590, inclusive na transformação final.
    O power-on (ponto -> linha -> tela, até POWER_T) é a física do tubo e fica de fora."""
    scene = nova_cena(font_path)
    fora = np.ones((H, W), bool)
    fora[SAFE_Y0:SAFE_Y1, SAFE_X0:SAFE_X1] = False
    ruins = []
    frames = list(range(int(math.ceil(POWER_T * FPS)), NFR, passo)) + [NFR - 1]
    for fi in frames:
        a = np.asarray(scene.draw(fi / FPS))
        n = int(np.count_nonzero((a > 8) & fora))
        if n:
            ruins.append((fi / FPS, n))
    if ruins:
        print(f"SAFE ZONE: {len(ruins)} frames com pixels fora. Primeiros:",
              ", ".join(f"{t:.2f}s ({n}px)" for t, n in ruins[:12]))
        return False
    print(f"SAFE ZONE OK: 0 pixels fora em {len(frames)} frames (passo {passo}).")
    return True


# =============================================================================
# 9. EXTRAS: capa, post.txt e roteiro do AI Studio
# =============================================================================
def _wrap(text, n):
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    return lines + [cur]


def render_capa(font_path, out):
    """Capa 1080x1920 no estilo CRT. O miolo fica dentro do recorte 3:4 que a grade do
    perfil mostra (y ~240..1680) e longe das bordas."""
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    grids = {}

    def g_(cw):
        if cw not in grids:
            grids[cw] = Grid(font_path, cw, 0, 0)
        return grids[cw]

    def texto(cw, x, y, s, lvl):
        g = g_(cw)
        d.text((x, y + g.dy), s, font=g.font, fill=int(round(min(lvl, 1.0) * 255)))

    titulo = _wrap(META["titulo"], 14)
    if len(titulo) == 2:                  # equilibra as 2 linhas (evita uma palavra sozinha)
        ws = META["titulo"].split()
        cortes = [(" ".join(ws[:i]), " ".join(ws[i:])) for i in range(1, len(ws))]
        cortes = [c for c in cortes if max(map(len, c)) <= 14]
        if cortes:
            titulo = list(min(cortes, key=lambda c: max(map(len, c))))
    bug = FORMATO == "bug_hunt"
    chamada = _C.get("CAPA_CHAMADA", "> COMENTA A LINHA" if bug else "> COMENTA A LETRA")
    saida = FORMATO == "saida_misteriosa"
    if bug:                       # o código numerado, como no vídeo
        linhas = [(DEF + " [ ? ]", None)] + [(f"{i + 1:>2} " + l, i) for i, l in enumerate(CODIGO)]
        ccw = min(24.0, 880.0 / max(len(l) for l, _ in linhas))
        meio = len(linhas) * 2.3 * ccw
    elif saida:                   # o programa e as 4 saídas
        linhas = [(l, "c") for l in CODIGO] + [("", None)] + [(f"{L}  {OPCOES[L]}", L) for L in LETTERS]
        ccw = min(24.0, 880.0 / max(len(l) for l, _ in linhas))
        meio = len(linhas) * 2.3 * ccw
    elif FORMATO == "antes_depois":   # as 2 versões e as 4 faixas (mesmo desenho da saída)
        saida = True
        linhas = [(l, "c") for k, l in turbo_linhas() if k in ("titulo", "antes", "depois")] + [("", None)] + \
                 [(f"{L}  {OPCOES[L][2]}", L) for L in LETTERS]
        ccw = min(24.0, 880.0 / max(len(l) for l, _ in linhas))
        meio = len(linhas) * 2.3 * ccw
    else:
        meio = 4 * 60
    # o acento de maiúscula (Ó, Ã, Ú...) sobe além da célula de 120 px e invadia a linha de
    # cima do título: só a linha com acento ganha folga (sem acento, a capa fica idêntica)
    acento = set("ÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÑ")
    folga = [0] + [30 if set(ln) & acento else 0 for ln in titulo[1:]]
    alturas = [92, 56, len(titulo) * 120 + sum(folga), 64, meio, 64, 60, 110, 52]
    y = H / 2 - sum(alturas) / 2
    # 1) a série numerada em vídeo inverso
    cw = 46.0
    tag = f"[ {SERIE_TAG} ]"
    x = W / 2 - len(tag) * cw / 2
    # com acento (SAÍDA), a caixa sobe para o acento escuro aparecer dentro dela
    topo = y + 1 - (22 if set(tag) & acento else 0)
    d.rectangle([x, topo, x + len(tag) * cw - 1, y + 2 * cw - 2], fill=int(INV * 255))
    texto(cw, x, y, tag.replace("[", " ").replace("]", " "), 0)
    y += alturas[0] + alturas[1]
    # 2) o título, grande
    for ln, f in zip(titulo, folga):
        y += f
        texto(60.0, W / 2 - len(ln) * 30.0, y, ln, BRIGHT)
        y += 120
    y += alturas[3]
    # 3) as 4 opções em aberto (no bug hunt: o código numerado)
    if bug:
        x = W / 2 - max(len(l) for l, _ in linhas) * ccw / 2
        for l, i in linhas:
            if i is None:
                texto(ccw, x, y, DEF, BRIGHT)
                texto(ccw, x + (len(DEF) + 1) * ccw, y, "[ ? ]", BRIGHT)
            else:
                texto(ccw, x, y, l[:GUT], DIM)
                texto(ccw, x + GUT * ccw, y, l[GUT:], NORM)
            y += 2.3 * ccw
    if saida:
        x = W / 2 - max(len(l) for l, _ in linhas) * ccw / 2
        for l, i in linhas:
            if i == "c":
                texto(ccw, x, y, l, NORM)
            elif i is not None:
                texto(ccw, x, y, l[:1], BRIGHT)
                texto(ccw, x + 3 * ccw, y, l[3:], NORM)
            y += 2.3 * ccw
    cw = 24.0
    for L in ([] if (bug or saida) else LETTERS):
        s = title_line(L, "[ ? ]", 30)
        x = W / 2 - len(s) * cw / 2
        texto(cw, x, y, s[:8], NORM)
        texto(cw, x + 8 * cw, y, s[8:-5], DIM)
        texto(cw, x + (len(s) - 5) * cw, y, s[-5:], BRIGHT)
        y += 60
    y += alturas[5]
    # 4) a chamada, com o cursor
    cw = 30.0
    x = W / 2 - (len(chamada) + 2) * cw / 2
    texto(cw, x, y, chamada, BRIGHT)
    cx = x + (len(chamada) + 1) * cw
    d.rectangle([cx + 1, y + 2 * cw * 0.14, cx + cw - 2, y + 2 * cw * 0.86], fill=255)
    y += alturas[6] + alturas[7]
    # 5) o perfil
    texto(26.0, W / 2 - len(PROFILE) * 13.0, y, PROFILE, NORM)
    rgb = CRT().process(img, 0)
    Image.fromarray(rgb).save(out)
    print("  capa:", out)


def escrever_post(out):
    fonte = META.get("fonte", "")
    gancho = FALAS[0][2]
    tags = ["#python", "#pythoniniciante", "#errocomumpython", "#entrevistadeprogramacao",
            "#programacao", "#aprenderprogramacao", "#codigo", "#dev"]
    if "leetcode" in fonte.lower():
        tags.append("#leetcode")
    tags += [t for t in _C.get("POST_TAGS", []) if t not in tags]
    corpo = _C.get("POST_TEXTO") or (
        f"{gancho}\n\n"
        f"{SERIE_TAG}: {META['titulo'].capitalize()}\n"
        + {"bug_hunt": "Onde está o bug? Comenta o número da linha 👇\n\n",
           "saida_misteriosa": "O que esse código imprime? Comenta A, B, C ou D 👇\n\n",
           "antes_depois": "Quantas vezes mais rápido? Chuta nos comentários: A, B, C ou D 👇 "
                           "(tempos medidos de verdade)\n\n"}.get(
            FORMATO, "Só uma das 4 opções funciona. Comenta A, B, C ou D 👇\n\n") +
        "Erro comum em Python que cai em entrevista de programação. "
        "Se você é Python iniciante, salva pra treinar.")
    with open(out, "w", encoding="utf-8") as f:
        f.write(corpo.strip() + "\n\n" + " ".join(tags) + "\n")
    print("  post:", out)


DIRECAO_VOZ = """\
Voz feminina em português do Brasil: jovem, confiante e técnica, com ritmo ágil e natural, sem soar robótica.
Termos de programação em inglês (nomes de funções, None, return, if, set, dict, get...) são pronunciados em inglês.
Leia os números exatamente como estão escritos (já estão por extenso).
Reticências são uma pausa curta. Linha em branco é uma respiração entre blocos.
A primeira frase é um gancho: diga com intriga, como quem conta um segredo.
{tom} O "Passou!" final sai com energia."""
TOM_VOZ = {"quiz": "Nas opções erradas, use o tom de quem pegou a pegadinha.",
           "bug_hunt": "Nos suspeitos, tom de investigação; ao achar o bug, tom de quem pegou o culpado.",
           "saida_misteriosa": "No passo a passo, tom de quem revela um truque; ao eliminar as erradas, tom de pegadinha.",
           "antes_depois": "Na versão lenta, tom de impaciência enquanto o cronômetro corre; na rápida, tom de espanto."}


def escrever_roteiro(out):
    blocos = [[fl for k, _, fl in FALAS if k == "abertura"]] + [[fl for k, _, fl in FALAS if k == L] for L in ETAPAS]
    palavras = sum(len(fl.split()) for _, _, fl in FALAS)
    fala_total = sum(b - a for a, b in TEMPOS)
    L_ = []
    L_.append(f"ROTEIRO GOOGLE AI STUDIO :: {ID} :: {SERIE_TAG} :: {META['titulo']}")
    L_.append("=" * 78)
    L_.append("")
    L_.append("COMO GERAR")
    L_.append("  1. AI Studio > Generate speech, modo single speaker, voz Aoede.")
    L_.append("  2. Cole o bloco 1 em 'System instructions' (ou no campo de estilo) e o bloco 2 no texto.")
    L_.append("  3. Baixe o WAV direto do AI Studio (sem gravar a tela) e salve como:")
    L_.append(f"       entrada/{ID}.wav")
    L_.append("")
    L_.append("1. SYSTEM INSTRUCTIONS / DIREÇÃO DE VOZ")
    L_.append("-" * 78)
    L_.append(DIRECAO_VOZ.format(tom=TOM_VOZ.get(FORMATO, "")))
    L_.append("")
    L_.append("2. TEXTO PARA GERAR O ÁUDIO")
    L_.append("-" * 78)
    L_.append("\n\n".join("\n".join(b) for b in blocos))
    L_.append("")
    L_.append(f"({palavras} palavras, ~{fala_total:.0f} s de fala)")
    L_.append("")
    L_.append("3. TABELA DE SINCRONIA" + ("  (ESTIMADA: refeita quando o WAV chegar)" if ESTIMADO else ""))
    L_.append("-" * 78)
    ev = []
    for i, (k, lg, fl) in enumerate(FALAS):
        a, b = TEMPOS[i]
        quem = "abertura" if k == "abertura" else (f"opção {k}" if FORMATO == "quiz" else k)
        ev.append((a, f"{a:6.2f}-{b:6.2f}  {quem:9s}  {lg}"))
    c0 = [s[0] for s in SUBS if "PAUSA" in s[2]][0]
    ev.append((c0 + 1e-3, f"{c0:6.2f}         tela       contagem regressiva até {BLOCOS_T[0][1]:.2f} s"))
    if FORMATO == "bug_hunt":
        for k, T in BLOCOS_T:
            if k[0] == "s" and k[1:].isdigit():
                nome = f"suspeito: linha {SUSPEITAS[int(k[1:]) - 1][0]} (zoom e depois 'ok')"
            else:
                nome = {"teste": "roda o teste", "bug": "zoom no bug + trace",
                        "fix": "a linha do bug é apagada e redigitada"}[k]
            ev.append((T, f"{T:6.2f}         tela       {nome}"))
        ev.append((RES["teste"], f"{RES['teste']:6.2f}         tela       [ FALHOU ]  {TESTE['res']}"))
        ev.append((RES["fix"], f"{RES['fix']:6.2f}         tela       [ PASSOU ]  {TESTES_OK['res']}"))
    if FORMATO == "saida_misteriosa":
        for k, T in BLOCOS_T:
            if k.startswith("passo"):
                p = PASSOS[int(k[5:]) - 1]
                nome = f"trace: ponteiro e zoom na linha {p['linha']}; variáveis no console"
            else:
                nome = {"elimina": "as saídas " + ", ".join(ELIMINA) + " são riscadas",
                        "revela": f"roda de verdade: {RODAR['cmd']}",
                        "licao": "a linha corrigida e a saída nova"}[k]
            ev.append((T, f"{T:6.2f}         tela       {nome}"))
        ev.append((RES["revela"], f"{RES['revela']:6.2f}         tela       [ PASSOU ]  a saída real é a opção {CORRETA}"))
    if FORMATO == "antes_depois":
        for k, T in BLOCOS_T:
            nome = {"antes": f"versão lenta: zoom e depois roda ({fmt_t(MEDICAO['antes'])})",
                    "depois": f"versão rápida: zoom e depois roda ({fmt_t(MEDICAO['depois'])})",
                    "placar": f"placar: {RAZAO:.0f}x mais rápido",
                    "licao": "a lição é digitada no console"}[k]
            ev.append((T, f"{T:6.2f}         tela       {nome}"))
        for k in ("antes", "depois"):
            ev.append((RES[k], f"{RES[k]:6.2f}         tela       o cronômetro para em {fmt_t(MEDICAO[k])}"))
        ev.append((RES["placar"], f"{RES['placar']:6.2f}         tela       [ PASSOU ]  faixa {CORRETA}: {OPCOES[CORRETA][2]}"))
    for L, T in RESOLVE:
        o = OPTIONS[L]
        ev.append((T, f"{T:6.2f}         tela       bloco da opção {L}: varredura + zoom no trecho"))
        ev.append((o["res_t"], f"{o['res_t']:6.2f}         tela       {'[ PASSOU ]' if o['ok'] else '[ FALHOU ]'}  {o['res']}"))
    ev.append((SCENE3_T, f"{SCENE3_T:6.2f}         tela       Cena 3: as letras viram o ícone (sem voz)"))
    ev.append((DUR, f"{DUR:6.2f}         fim"))
    L_ += [s for _, s in sorted(ev)]
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(L_) + "\n")
    print("  roteiro:", out)


def escrever_extras(font_path):
    os.makedirs(SAIDA, exist_ok=True)
    escrever_roteiro(os.path.join(SAIDA, "roteiro_google_ai_studio.txt"))
    escrever_post(os.path.join(SAIDA, "post.txt"))
    render_capa(font_path, os.path.join(SAIDA, "capa.png"))


# =============================================================================
# 10. MAIN
# =============================================================================
def workers_padrao():
    """Cada processo (CRT + x264) chega a ~1 GB; com jogos e navegador abertos, 8 estoura."""
    n = max(1, min(8, os.cpu_count() or 2))
    try:
        import psutil
        n = max(1, min(n, int(psutil.virtual_memory().available / 1e9 / 1.0) - 1))
    except Exception:
        pass
    return n


def main():
    ap = argparse.ArgumentParser(description="Motor de vídeo do crt_code")
    ap.add_argument("conteudo", help="conteudos/<id>.py")
    ap.add_argument("--workers", type=int, default=workers_padrao(),
                    help="processos em paralelo (padrão: 8, limitado a ~1 GB de RAM livre por processo)")
    ap.add_argument("--stills", type=str, default="", help="tempos (s) separados por vírgula para salvar PNGs")
    ap.add_argument("--testar", action="store_true", help="testa as 4 opções contra a referência")
    ap.add_argument("--extras", action="store_true", help="só roteiro, post.txt e capa")
    ap.add_argument("--checar", action="store_true", help="safe zone em todos os frames")
    ap.add_argument("--narracao", type=str, default=NARRACAO_PADRAO,
                    help="WAV da narração; com NARRACAO no conteúdo, gera também video_com_narracao.mp4")
    ap.add_argument("--forcar", action="store_true", help="renderiza mesmo fora de 65 a 70 s")
    ap.add_argument("--medir", action="store_true", help="antes e depois: mede as 2 versões nesta máquina")
    args = ap.parse_args()
    if args.medir:
        if FORMATO != "antes_depois":
            sys.exit("--medir só vale para o formato antes_depois")
        medir_turbo()
        return
    if FORMATO == "antes_depois" and MEDICAO_FALTA and not args.testar:
        sys.exit("Sem MEDICAO no conteúdo: rode primeiro com --medir (mede de verdade nesta máquina).")

    print(f"{ID} :: {SERIE_TAG} :: {DUR:.2f} s (Cena 3 em {SCENE3_T:.2f} s; tempos "
          f"{'ESTIMADOS pelo roteiro' if ESTIMADO else 'da narração'})")
    if args.testar:
        sys.exit(0 if testar() else 1)
    if DURACAO_ERRO:
        print("ERRO de duração:", DURACAO_ERRO)
        if not (args.forcar or args.extras):
            sys.exit(1)
    os.makedirs(SAIDA, exist_ok=True)
    font_path = find_font()
    if args.extras:
        escrever_extras(font_path)
        return
    if args.stills:
        render_stills(font_path, "auto" if args.stills == "auto" else [float(x) for x in args.stills.split(",")])
        return
    if args.checar:
        sys.exit(0 if checar_safe_zone(font_path) else 1)

    ff = ffmpeg_exe()
    tmp = tempfile.mkdtemp(prefix="crt_")
    try:
        print("Sintetizando a trilha ...")
        wav = os.path.join(tmp, "trilha.wav")
        bed = build_audio(nova_cena(font_path), wav)
        wav_voz = None
        if NARRACAO and args.narracao and os.path.exists(args.narracao):
            print("Mixando a narração:", args.narracao)
            wav_voz = os.path.join(tmp, "trilha_voz.wav")
            mix_voice(bed, load_narration(args.narracao), wav_voz)

        seg_len = FPS * 5
        jobs = []
        for k, f0 in enumerate(range(0, NFR, seg_len)):
            jobs.append((font_path, f0, min(NFR, f0 + seg_len), os.path.join(tmp, f"seg_{k:03d}.mp4"), ff))
        print(f"Renderizando {NFR} frames em {len(jobs)} segmentos com {args.workers} processo(s) ...")
        if args.workers > 1:
            import multiprocessing as mp
            with mp.Pool(args.workers) as pool:
                for i, p in enumerate(pool.imap(render_segment, jobs)):
                    print(f"  segmento {i + 1}/{len(jobs)} pronto")
        else:
            for i, j in enumerate(jobs):
                render_segment(j)
                print(f"  segmento {i + 1}/{len(jobs)} pronto")

        lst = os.path.join(tmp, "lista.txt")
        with open(lst, "w") as f:
            for j in jobs:
                f.write("file '" + j[3].replace("\\", "/") + "'\n")
        print("Juntando vídeo e áudio ...")
        saidas = [(wav, os.path.join(SAIDA, "video_sem_narracao.mp4"))]
        if wav_voz:
            saidas.append((wav_voz, os.path.join(SAIDA, "video_com_narracao.mp4")))
        for audio, out in saidas:
            subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                            "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-t", f"{DUR:.3f}",
                            "-movflags", "+faststart", out], check=True)
            print("Pronto:", out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    escrever_extras(font_path)


if __name__ == "__main__":
    main()
