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
OPTIONS = _C["OPTIONS"]
LETTERS = ["A", "B", "C", "D"]
ORDEM = _C["ORDEM"]
SERIE_TAG = f"{META['serie']} #{META['numero']:02d}"

# Cabeçalho: série numerada (nunca "LeetCode" na tela), exemplo e título
HEADER = [
    (f"{SERIE_TAG} :: {META['dificuldade']} :: PYTHON", BRIGHT),
    ("=", DIM),                                         # régua: ocupa a largura toda
    (_C["EXEMPLO"], NORM),
    (META["titulo"], BRIGHT),
]

# Falas na ordem do vídeo: a abertura (1ª = gancho; a última fala em PAUSA) e
# 2 por opção (1ª = o bug, durante o zoom; 2ª = o teste, termina no resultado).
FALAS = [("abertura", lg, fl) for lg, fl in _C["ABERTURA"]]
for _L in ORDEM:
    FALAS += [(_L, lg, fl) for lg, fl in _C["RESOLUCAO"][_L]]

assert sorted(ORDEM) == LETTERS, "ORDEM precisa ter A, B, C e D"
assert [L for L in LETTERS if OPTIONS[L]["ok"]] == [ORDEM[-1]], "a correta (única) resolve por último"
assert all(len(_C["RESOLUCAO"][L]) == 2 for L in LETTERS), "cada opção tem exatamente 2 falas"
assert any("PAUSA" in lg for lg, _ in _C["ABERTURA"]), "a abertura precisa de uma legenda com PAUSA"

SEG_POR_PALAVRA = 0.345     # ritmo medido da Aoede no AI Studio (~2,9 palavras/s)
RES_LEAD = 0.40             # o resultado cai ~0,4 s antes do fim da 2ª fala (a última palavra)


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
                t = pb + 0.60                             # respiro depois do resultado
        out.append((round(t, 2), round(t + dur_fala(fl), 2)))
    return out


ESTIMADO = "TEMPOS" not in _C
TEMPOS = estimar_tempos() if ESTIMADO else [tuple(x) for x in _C["TEMPOS"]]
assert len(TEMPOS) == len(FALAS), f"TEMPOS tem {len(TEMPOS)} itens; FALAS tem {len(FALAS)}"

# Derivados: blocos da resolução, instante do resultado, início da Cena 3 e legendas
RESOLVE, _first = [], {}
for _k, (_kind, _, _) in enumerate(FALAS):
    if _kind != "abertura" and _kind not in _first:
        _first[_kind] = _k
for _L in ORDEM:
    RESOLVE.append((_L, round(TEMPOS[_first[_L]][0] - 0.30, 3)))
    OPTIONS[_L]["res_t"] = _C.get("RES_T", {}).get(_L, round(TEMPOS[_first[_L] + 1][1] - RES_LEAD, 3))
# a Cena 3 espera o PASSOU respirar (pulso de bloom + acorde, ~0,9 s)
SCENE3_T = round(max(TEMPOS[-1][1] + 0.25, OPTIONS[ORDEM[-1]]["res_t"] + 0.9), 3)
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
GAPS = dict(hdr=1.5, opt=1.0, prompt=1.2, log=1.2)   # pesos das folgas verticais


def compute_layout():
    """Escolhe o maior tamanho de célula que cabe na safe zone (largura e altura)."""
    W_av, H_av = SAFE_X1 - SAFE_X0, SAFE_Y1 - SAFE_Y0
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
    # contagem regressiva do "pausa e escolhe" (legenda da Cena 1 que fala em PAUSA)
    t_res0 = RESOLVE[0][1]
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


def title_line(L, status, cols):
    head = f"OPÇÃO {L} "
    dots = cols - len(head) - 1 - len(status)
    return head + "." * dots + " " + status


# ---- Dinâmica da Cena 2 ----
CAM_EASE = 0.45          # duração de cada movimento de câmera (push-in, pan, pull-out)
CAM_ZMIN, CAM_ZMAX = 1.45, 2.10   # faixa de zoom do push-in (tamanho da grade)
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
        opt_rows = [1 + len(OPTIONS[L]["code"]) for L in LETTERS]
        top = SAFE_Y0 + pad + len(HEADER) * ch
        used = (sum(opt_rows) + PROMPT_ROWS) * ch
        wsum = GAPS["hdr"] + GAPS["opt"] * (len(LETTERS) - 1) + GAPS["prompt"] + GAPS["log"]
        unit = max(0.0, (log_y - top) - used) / wsum
        y = top + GAPS["hdr"] * unit
        self.opt_y = {}
        for k, L in enumerate(LETTERS):
            self.opt_y[L] = y
            y += opt_rows[k] * ch + (GAPS["opt"] * unit if k < len(LETTERS) - 1 else 0)
        self.prompt_y = y + GAPS["prompt"] * unit
        self.capture = None
        self.capture_rects = []
        self.font_path = font_path
        self.tl = build_timeline(self.cols)
        self.cam = None
        self.zfonts = {}
        self.build_camera()
        self.build_morph()

    # ---------- Cena 3: transformação do último frame no ícone
    def build_morph(self):
        # 1) captura todos os caracteres do último frame da Cena 2
        self.capture, self.capture_rects = [], []
        self.draw(SCENE3_T - 1e-3, _img=Image.new("L", (8, 8)))
        glyphs, self.capture = self.capture, None
        real = sorted([g for g in glyphs if not g["filler"]], key=lambda g: (round(g["y"]), g["x"]))
        self.morph_filler = [g for g in glyphs if g["filler"]]
        # 2) escolhe o tamanho de célula do ícone para usar ~todas as letras
        best = None
        for k in range(0, 25):
            cw = 16.0 - 0.25 * k                    # 16 .. 10
            cells, ncol, nrow = make_icon(cw, 2 * cw)
            if best is None or (len(cells) <= len(real) and len(cells) > len(best[1])) \
                    or len(best[1]) > len(real):
                best = (cw, cells, ncol, nrow)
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
            fx["sweeps"].append(b["T"])
            if b["ok"]:
                fx["sweeps"].append(b["res_t"])
                fx["surges"].append(b["res_t"])
            else:
                fx["jolts"].append(b["res_t"])
            if foc:
                n = len(foc)
                h = (b["zout"] - b["zin"] - E * n) / n
                t = b["zin"]
                keys.append((t,) + I)
                for (li, tok) in foc:
                    line = OPTIONS[L]["code"][li]
                    pos = line.find(tok)
                    assert pos >= 0, f"trecho de focus não encontrado: {tok!r} em {line!r}"
                    y = self.opt_y[L] + (li + 1) * ch + ch / 2
                    z = min(CAM_ZMAX, max(CAM_ZMIN, (self.VX1 - self.VX0) / ((len(tok) + 14) * cw)))
                    x_end = SAFE_X0 + (2 + pos + len(tok) + 2) * cw
                    # se der para ler a linha desde o início sem cair abaixo do zoom
                    # mínimo, abre um pouco o enquadramento em vez de cortar o começo
                    z_fit = (self.VX1 - self.VX0) / (x_end - SAFE_X0)
                    if z_fit >= CAM_ZMIN:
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
                self.draw_options(d, t)
                self.draw_prompt(d, t)
            else:                       # mundo desenhado com zoom e recortado no viewport
                wimg = Image.new("L", (W, H), 0)
                wd = ImageDraw.Draw(wimg)
                self.cam = cam
                self.draw_header(wd, t)
                self.draw_options(wd, t)
                self.draw_prompt(wd, t)
                self.cam = None
                box = (int(self.VX0), int(self.VY0), int(self.VX1), int(self.VY1))
                img.paste(wimg.crop(box), box[:2])
            self.draw_log(d, t)         # o LOG fica fora da câmera, como linha de status
        else:
            self.draw_end(d, t)
        return img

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
    scene = Scene(font_path)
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
        if b["tr_t"]:
            ts.append(min(b["res_t"] - 0.1, b["tr_t"][-1] + 0.15))
        ts.append(b["res_t"] + (0.25 if b["ok"] else 0.08))
    ts += [SCENE3_T + 0.25, SCENE3_T + 1.2, SCENE3_T + 2.2, FLIP_T0 + FLIP_DUR / 2,
           scene.tl["name"].end + 0.2, DUR - 0.3]
    return [round(t, 2) for t in ts]


def render_stills(font_path, times, outdir=None):
    outdir = outdir or os.path.join(SAIDA, "stills")
    os.makedirs(outdir, exist_ok=True)
    scene = Scene(font_path)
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
    for L in LETTERS:
        sp = tl["opts"][L]
        for t in sp["title"].times[:8]:
            m.add(t, fo.key(), 0.12)
        ticks(sp["title"].times[8:], 0.03, 0.04)
        for c in sp["code"]:
            ticks(c.times, 0.024, 0.05, c.text)

    # --- pulso de contagem: "pausa e escolhe"
    c_end = tl["count"][1]
    for k in range(14):
        t = c_end - 6.5 + k * 0.5
        if t >= c_end - 0.1:
            break
        nn = int(0.12 * SR)
        s = signal.sosfilt(lp(700), polyblep_square(np.full(nn, 110.0))) * env(nn, 0.002, 0.04)
        m.add(t, s, 0.05 + 0.004 * k, send=0.15)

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
def testar(n_aleatorios=5000):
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
    scene = Scene(font_path)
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
    chamada = _C.get("CAPA_CHAMADA", "> COMENTA A LETRA")
    alturas = [92, 56, len(titulo) * 120, 64, 4 * 60, 64, 60, 110, 52]
    y = H / 2 - sum(alturas) / 2
    # 1) a série numerada em vídeo inverso
    cw = 46.0
    tag = f"[ {SERIE_TAG} ]"
    x = W / 2 - len(tag) * cw / 2
    d.rectangle([x, y + 1, x + len(tag) * cw - 1, y + 2 * cw - 2], fill=int(INV * 255))
    texto(cw, x, y, tag.replace("[", " ").replace("]", " "), 0)
    y += alturas[0] + alturas[1]
    # 2) o título, grande
    for ln in titulo:
        texto(60.0, W / 2 - len(ln) * 30.0, y, ln, BRIGHT)
        y += 120
    y += alturas[3]
    # 3) as 4 opções em aberto
    cw = 24.0
    for L in LETTERS:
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
        f"{SERIE_TAG}: {META['titulo'].capitalize()}\nSó uma das 4 opções funciona. Comenta A, B, C ou D 👇\n\n"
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
Nas opções erradas, use o tom de quem pegou a pegadinha. O "Passou!" final sai com energia."""


def escrever_roteiro(out):
    blocos = [[fl for k, _, fl in FALAS if k == "abertura"]] + [[fl for k, _, fl in FALAS if k == L] for L in ORDEM]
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
    L_.append(DIRECAO_VOZ)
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
        quem = "abertura" if k == "abertura" else f"opção {k}"
        ev.append((a, f"{a:6.2f}-{b:6.2f}  {quem:9s}  {lg}"))
    c0 = [s[0] for s in SUBS if "PAUSA" in s[2]][0]
    ev.append((c0 + 1e-3, f"{c0:6.2f}         tela       contagem regressiva até {RESOLVE[0][1]:.2f} s"))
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
    args = ap.parse_args()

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
        bed = build_audio(Scene(font_path), wav)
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
