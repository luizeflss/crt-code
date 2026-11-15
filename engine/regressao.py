#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
regressao.py: confere que uma mudança no motor não alterou um vídeo de referência.

Assinatura = hash dos frames do draw() (a cada 7 frames), de 5 stills com o CRT e da
trilha sintetizada. Ela fica em engine/regressao/<id>.txt (versionado).

  python engine/regressao.py conteudos/quiz-two-sum.py --salvar   # grava a referência
  python engine/regressao.py conteudos/quiz-two-sum.py            # compara (sai com erro se mudou)

Rode para todos os vídeos de referência (um por formato) depois de mexer no motor.
"""
import os
import sys
import hashlib
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    os.environ["CRT_CONTEUDO"] = os.path.abspath(args[0])
    sys.path.insert(0, AQUI)
    import warnings
    warnings.simplefilter("ignore")
    import numpy as np
    import gerar_video_crt as g

    fp = g.find_font()
    sc = g.nova_cena(fp)
    h1 = hashlib.sha256()
    for fi in range(0, g.NFR, 7):
        h1.update(np.asarray(sc.draw(fi / g.FPS)).tobytes())
    crt = g.CRT(sc.fx)
    h2 = hashlib.sha256()
    for u in (0.02, 0.35, 0.55, 0.88, 0.95):
        fi = int(round(u * g.DUR * g.FPS))
        crt.prev = None
        for fj in range(max(0, fi - g.WARMUP), fi + 1):
            rgb = crt.process(sc.draw(fj / g.FPS), fj)
        h2.update(rgb.tobytes())
    with tempfile.TemporaryDirectory() as tmp:
        mix = g.build_audio(g.nova_cena(fp), os.path.join(tmp, "bed.wav"))
    h3 = hashlib.sha256(np.round(mix * 32767).astype(np.int32).tobytes())
    assin = f"frames {h1.hexdigest()[:16]}  crt {h2.hexdigest()[:16]}  audio {h3.hexdigest()[:16]}  NFR {g.NFR}"
    ref = os.path.join(AQUI, "regressao", g.ID + ".txt")
    if "--salvar" in sys.argv:
        os.makedirs(os.path.dirname(ref), exist_ok=True)
        with open(ref, "w", encoding="utf-8") as f:
            f.write(assin + "\n")
        print("referência salva:", assin)
        return
    if not os.path.exists(ref):
        sys.exit(f"sem referência para {g.ID}; rode com --salvar primeiro")
    antes = open(ref, encoding="utf-8").read().strip()
    print("referência:", antes)
    print("agora:     ", assin)
    if antes != assin:
        sys.exit("REGRESSÃO: o vídeo mudou.")
    print("REGRESSÃO OK: idêntico.")


if __name__ == "__main__":
    main()
