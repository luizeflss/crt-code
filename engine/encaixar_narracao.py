#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
encaixar_narracao.py: encaixa o WAV do AI Studio nas falas de um conteúdo.

  1. Detecta a fala pela energia (janelas de 10 ms, limiar ~ -35 dB do pico) e
     descarta o silêncio do começo e do fim.
  2. Liga os trechos de voz às falas do conteúdo (ABERTURA + RESOLUCAO) por
     programação dinâmica: as fronteiras caem nas pausas mais longas e cada fala
     fica com uma duração proporcional ao seu número de palavras.
  3. Monta a linha do tempo do vídeo pela fala real:
       gancho em 0,3 s; contagem regressiva depois da fala da PAUSA; 0,6 s entre
       blocos; pausas naturais dentro dos blocos. Se o vídeo passar de 70 s,
       encurta as pausas (mín. 0,10 s); em último caso acelera a voz até 1,10x
       (atempo). Nunca acelera além disso: aí o texto precisa encurtar.
  4. Grava TEMPOS, NARRACAO e RES_T no fim de conteudos/<id>.py, entre marcadores.

Uso (da raiz do repositório):
  python engine/encaixar_narracao.py conteudos/<id>.py              # usa entrada/<id>.wav
  python engine/encaixar_narracao.py conteudos/<id>.py --wav x.wav --limiar -36
  python engine/encaixar_narracao.py conteudos/<id>.py --seco       # só mostra, não grava

Depois: python engine/gerar_video_crt.py conteudos/<id>.py --workers 8
"""
import os
import re
import sys
import math
import argparse
import subprocess

import numpy as np
from scipy.io import wavfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
INI, FIM = "# >>> NARRAÇÃO (gerado por engine/encaixar_narracao.py; não editar à mão)", "# <<< NARRAÇÃO"


def carregar_motor(conteudo):
    """Importa o motor só para ler FALAS e as constantes (sem os TEMPOS antigos)."""
    os.environ["CRT_CONTEUDO"] = os.path.abspath(conteudo)
    sys.path.insert(0, AQUI)
    import gerar_video_crt as g
    return g


def ler_wav(path):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")              # o WAV do AI Studio traz um chunk LIST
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
    return int(sr), x


def detectar(x, sr, limiar_db, janela=0.010, fundir=0.09, min_voz=0.06, folga=0.03):
    n = int(sr * janela)
    m = len(x) // n
    rms = np.sqrt(np.mean(x[: m * n].reshape(m, n) ** 2, axis=1)) + 1e-12
    db = 20 * np.log10(rms / rms.max())
    voz = db > limiar_db
    runs, i = [], 0
    while i < m:
        if voz[i]:
            j = i
            while j < m and voz[j]:
                j += 1
            runs.append([i * janela, j * janela])
            i = j
        else:
            i += 1
    out = []
    for a, b in runs:
        if out and a - out[-1][1] < fundir:
            out[-1][1] = b
        else:
            out.append([a, b])
    out = [r for r in out if r[1] - r[0] >= min_voz]
    dur = len(x) / sr
    for k, r in enumerate(out):                 # folga para consoantes fracas nas pontas
        lo = out[k - 1][1] if k else 0.0
        hi = out[k + 1][0] if k + 1 < len(out) else dur
        r[0] = max(lo, r[0] - folga, (lo + r[0]) / 2)
        r[1] = min(hi, r[1] + folga, (hi + r[1]) / 2)
    return out


def alinhar(runs, esperado):
    """Escolhe N-1 pausas como fronteiras entre as N falas (programação dinâmica)."""
    M, N = len(runs), len(esperado)
    if M < N:
        sys.exit(f"Só {M} trechos de voz para {N} falas. Tente um limiar mais alto (ex.: --limiar -30).")
    gaps = [runs[i][0] - runs[i - 1][1] for i in range(1, M)]   # gaps[i-1] antes do run i
    total = runs[-1][1] - runs[0][0]
    s = (total - (N - 1) * float(np.median(sorted(gaps)[-(N - 1):]))) / sum(esperado)
    W, A = 6.0, 1.0
    NEG = -1e18
    dp = np.full((N + 1, M + 1), NEG)
    back = np.zeros((N + 1, M + 1), int)
    dp[0][0] = 0.0
    for k in range(1, N + 1):
        e = s * esperado[k - 1]
        for j in range(k, M - (N - k) + 1):
            best, arg = NEG, -1
            for i in range(k - 1, j):
                if dp[k - 1][i] <= NEG / 2:
                    continue
                d = runs[j - 1][1] - runs[i][0]
                sc = dp[k - 1][i] - W * ((d - e) / e) ** 2
                if k > 1:
                    sc += A * math.log(max(gaps[i - 1], 0.01))
                if sc > best:
                    best, arg = sc, i
            dp[k][j], back[k][j] = best, arg
    falas, j = [], M
    for k in range(N, 0, -1):
        i = back[k][j]
        falas.append((runs[i][0], runs[j - 1][1]))
        j = i
    return falas[::-1], s


def montar(g, falas_wav, gap_mult=1.0, cont_min=4.0, bloco=0.60):
    kinds = [k for k, _, _ in g.FALAS]
    tempos = []
    for k, (a, b) in enumerate(falas_wav):
        if k == 0:
            t = g.POWER_T
        else:
            pa, pb = tempos[-1]
            nat = a - falas_wav[k - 1][1]
            if kinds[k] == kinds[k - 1]:
                cap = 0.80 if kinds[k] == "abertura" else 0.60
                t = pb + min(max(nat * gap_mult, 0.10), cap)
            elif kinds[k - 1] == "abertura":
                t = max(pb + 0.45, pa + cont_min) + 0.30          # contagem regressiva
            else:
                t = pb + bloco
        tempos.append((round(t, 3), round(t + (b - a), 3)))
    # como no motor: a Cena 3 vem 0,25 s depois da última fala e 0,9 s depois do resultado
    # final (~RES_LEAD antes do fim da fala dele). Na saída misteriosa e no TURBO, a última
    # fala é a lição, que vem DEPOIS do resultado: aí vale só o 0,25 s.
    k_fin = g.RES_FALAS[g.FINAL_RES]
    s3 = max(tempos[-1][1] + 0.25, tempos[k_fin][1] - g.RES_LEAD + 0.9)
    return tempos, s3


def ajustar(g, falas_wav):
    """Procura pausas que deixem o vídeo entre 65 e 70 s."""
    s3_max = g.DUR_MAX - g.END_MIN
    s3_min = g.DUR_MIN + 0.5 - g.END_MAX
    tempos, s3 = montar(g, falas_wav)
    if s3 > s3_max:
        for u in np.linspace(0, 1, 21):
            tempos, s3 = montar(g, falas_wav, 1 - 0.7 * u, 4.0 - 1.0 * u, 0.60 - 0.15 * u)
            if s3 <= s3_max:
                return tempos, s3, None
        return tempos, s3, "longo"
    if s3 < s3_min:
        for u in np.linspace(0, 1, 21):
            tempos, s3 = montar(g, falas_wav, 1 + 0.5 * u, 4.0 + 1.5 * u, 0.60 + 0.6 * u)
            if s3 >= s3_min:
                return tempos, s3, None
        return tempos, s3, "curto"
    return tempos, s3, None


def atempo(src, fator, dst):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-filter:a", f"atempo={fator:.4f}", dst], check=True)


def gravar(conteudo, bloco):
    with open(conteudo, encoding="utf-8") as f:
        s = f.read()
    if INI in s:
        s = re.sub(re.escape(INI) + r".*?" + re.escape(FIM), lambda m: bloco, s, flags=re.S)
    else:
        s = s.rstrip() + "\n\n" + bloco + "\n"
    with open(conteudo, "w", encoding="utf-8") as f:
        f.write(s)


def main():
    ap = argparse.ArgumentParser(description="Encaixa a narração do AI Studio nas falas do conteúdo")
    ap.add_argument("conteudo")
    ap.add_argument("--wav", default=None, help="padrão: entrada/<id>.wav")
    ap.add_argument("--limiar", type=float, default=-35.0, help="dB abaixo do pico (-32 a -38)")
    ap.add_argument("--seco", action="store_true", help="só mostra o resultado, não grava")
    args = ap.parse_args()

    g = carregar_motor(args.conteudo)
    wav = args.wav or os.path.join(RAIZ, "entrada", g.ID + ".wav")
    if not os.path.exists(wav):
        sys.exit(f"WAV não encontrado: {wav}")
    esperado = [g.dur_fala(fl) for _, _, fl in g.FALAS]

    usado, fator = wav, 1.0
    for _ in range(2):
        sr, x = ler_wav(usado)
        runs = detectar(x, sr, args.limiar)
        falas_wav, escala = alinhar(runs, esperado)
        tempos, s3, prob = ajustar(g, falas_wav)
        if prob != "longo" or fator != 1.0:
            break
        # último recurso: acelerar a voz (até 1,10x)
        excesso = s3 - (g.DUR_MAX - g.END_MIN)
        fala = sum(b - a for a, b in falas_wav)
        fator = round(min(1.10, fala / max(1.0, fala - excesso - 0.3)), 3)
        os.makedirs(os.path.join(RAIZ, "saida", g.ID), exist_ok=True)
        usado = os.path.join(RAIZ, "saida", g.ID, "narracao_atempo.wav")
        print(f"Fala longa demais: acelerando a voz {fator}x (atempo) -> {usado}")
        atempo(wav, fator, usado)

    print(f"WAV: {usado}  ({len(x) / sr:.2f} s, {len(runs)} trechos de voz, limiar {args.limiar} dB)")
    print(f"Ritmo real: {escala:.2f}x o estimado\n")
    print(" fala  wav(início-fim)   vídeo(início-fim)   real/estim.  legenda")
    alertas = 0
    for k, ((kind, lg, fl), (a, b), (va, vb), e) in enumerate(zip(g.FALAS, falas_wav, tempos, esperado)):
        r = (b - a) / (escala * e)
        flag = "" if 0.65 <= r <= 1.5 else "  <-- confira"
        alertas += bool(flag)
        print(f" {k:3d}  {a:6.2f}-{b:6.2f}    {va:6.2f}-{vb:6.2f}      {r:4.2f}     {lg[:44]}{flag}")

    # instante do resultado: a(s) última(s) palavra(s) da fala que termina no resultado
    res_t = {}
    n_pal = getattr(g, "_C", {}).get("RES_PALAVRAS", {})
    res_med = {}
    for L, k in g.RES_FALAS.items():
        va, vb = tempos[k]
        ritmo = (vb - va) / max(0.1, escala * esperado[k])
        n = n_pal.get(L, 1)
        res_t[L] = round(max(va + 0.3, vb - (0.30 * n + 0.10) * ritmo), 3)
        # palavra isolada por uma pausa (ex.: "... O de N. Passou!"): mede direto no WAV
        a, b = falas_wav[k]
        rs = [r for r in runs if r[0] >= a - 0.01 and r[1] <= b + 0.01]
        if n == 1 and len(rs) >= 2 and rs[-1][1] - rs[-1][0] <= 0.6 and rs[-1][0] - rs[-2][1] >= 0.25:
            res_t[L] = round(va + (rs[-1][0] - a) + 0.03, 3)
            res_med[L] = True

    s3 = max(s3, res_t[g.FINAL_RES] + 0.9)                # o mesmo cálculo do motor
    dur = math.ceil(max(g.DUR_MIN + 0.5, s3 + g.END_MIN) * g.FPS) / g.FPS
    print(f"\nCena 3 em {s3:.2f} s  ->  vídeo de {dur:.2f} s")
    print("Resultados: " + "  ".join(f"{L} {res_t[L]:.2f}s{' (medido)' if L in res_med else ''}" for L in g.RES_FALAS))
    if prob == "longo":
        sys.exit("ERRO: mesmo a 1,10x a fala passa de 70 s. Encurte o texto do roteiro e gere o WAV de novo.")
    if prob == "curto":
        sys.exit("ERRO: a fala é curta demais para 65 s, mesmo com pausas maiores. Alongue o texto.")
    if alertas:
        print(f"\nATENÇÃO: {alertas} fala(s) com duração estranha. Confira se o TTS pulou ou juntou frases,"
              " ou ajuste --limiar.")

    narr = [(round(a, 3), round(b, 3), va) for (a, b), (va, _) in zip(falas_wav, tempos)]
    linhas = [INI,
              f"# WAV: {os.path.relpath(wav, RAIZ).replace(os.sep, '/')}" + (f" (atempo {fator}x)" if fator != 1.0 else ""),
              "TEMPOS = [", *[f"    ({a:.3f}, {b:.3f})," for a, b in tempos], "]",
              "NARRACAO = [", *[f"    ({a:.3f}, {b:.3f}, {v:.3f})," for a, b, v in narr], "]",
              "RES_T = {" + ", ".join(f'"{L}": {res_t[L]:.3f}' for L in g.RES_FALAS) + "}"]
    if fator != 1.0:
        linhas.append(f'NARRACAO_ARQUIVO = "{os.path.relpath(usado, RAIZ).replace(os.sep, "/")}"')
    linhas.append(FIM)
    if args.seco:
        print("\n(--seco: nada gravado)")
        return
    gravar(args.conteudo, "\n".join(linhas))
    print(f"\nGravado em {args.conteudo}. Agora: python engine/gerar_video_crt.py {args.conteudo} --workers 8")


if __name__ == "__main__":
    main()
