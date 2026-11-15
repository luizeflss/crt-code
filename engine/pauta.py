#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pauta.py: lê e atualiza o pauta.json (sem bagunçar o formato do arquivo).

  python engine/pauta.py status                       resumo por formato e status
  python engine/pauta.py proximo quiz [-n 3]          próximos pendentes + número e letras sugeridos
  python engine/pauta.py iniciar <id> [--letra B]     reserva o número da série (status em_producao)
  python engine/pauta.py produzido <id>               vídeo sem voz pronto (data de hoje)
  python engine/pauta.py postado <id> [--data AAAA-MM-DD]
  python engine/pauta.py mostrar <id>

Status: pendente -> em_producao -> produzido -> postado.
Letra correta (quiz, saída misteriosa, antes e depois): diferente das 2 últimas usadas.
"""
import os
import sys
import json
import datetime
import argparse

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ = os.path.join(RAIZ, "pauta.json")
FORMATOS = ["quiz", "bug_hunt", "saida_misteriosa", "antes_depois"]
COM_LETRA = {"quiz", "saida_misteriosa", "antes_depois"}
STATUS = ["pendente", "em_producao", "produzido", "postado"]
FIM_ITEM = ["letra_correta", "numero", "status", "produzido_em", "postado_em"]


def ler():
    with open(ARQ, encoding="utf-8") as f:
        return json.load(f)


def j(v):
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{j(k)}: {j(x)}" for k, x in v.items()) + " }"
    return json.dumps(v, ensure_ascii=False, separators=(", ", ": "))


def gravar(d):
    """Mesmo layout do arquivo escrito à mão: um campo por linha; o fim do item numa linha só."""
    m = d["meta"]
    out = ["{", '  "meta": {']
    mk = list(m)
    for i, k in enumerate(mk):
        v = m[k]
        sep = "," if i < len(mk) - 1 else ""
        if k == "series":
            out.append('    "series": {')
            sk = list(v)
            for n, s in enumerate(sk):
                vv = v[s]
                out.append(f'      {j(s)}: {{ "rotulo": {j(vv["rotulo"])}, "proximo_numero": {vv["proximo_numero"]} }}'
                           + ("," if n < len(sk) - 1 else ""))
            out.append("    }" + sep)
        elif isinstance(v, list) and v and isinstance(v[0], (dict, str)) and k != "letras_corretas_usadas":
            out.append(f"    {j(k)}: [")
            for n, it in enumerate(v):
                out.append("      " + j(it) + ("," if n < len(v) - 1 else ""))
            out.append("    ]" + sep)
        else:
            out.append(f"    {j(k)}: {j(v)}{sep}")
    out.append("  },")
    out.append('  "desafios": [')
    ds = d["desafios"]
    for n, it in enumerate(ds):
        if n and it["formato"] != ds[n - 1]["formato"]:
            out.append("")
        out.append("    {")
        corpo = [k for k in it if k not in FIM_ITEM]
        for k in corpo:
            out.append(f"      {j(k)}: {j(it[k])},")
        out.append("      " + ", ".join(f"{j(k)}: {j(it.get(k))}" for k in FIM_ITEM))
        out.append("    }" + ("," if n < len(ds) - 1 else ""))
    out.append("  ]")
    out.append("}")
    txt = "\n".join(out) + "\n"
    assert json.loads(txt) == d
    with open(ARQ, "w", encoding="utf-8") as f:
        f.write(txt)


def achar(d, ident):
    for it in d["desafios"]:
        if it["id"] == ident:
            return it
    sys.exit(f"id não encontrado na pauta: {ident}")


def letras_sugeridas(d, extra=()):
    usadas = d["meta"]["letras_corretas_usadas"] + list(extra)
    proibidas = set(usadas[-2:])
    # prefere a letra menos usada nas últimas 8
    rec = usadas[-8:]
    return sorted([L for L in "ABCD" if L not in proibidas], key=lambda L: (rec.count(L), L))


def hoje():
    return datetime.date.today().isoformat()


def main():
    ap = argparse.ArgumentParser(description="Pauta do crt_code")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p = sub.add_parser("proximo")
    p.add_argument("formato", choices=FORMATOS)
    p.add_argument("-n", type=int, default=1)
    p = sub.add_parser("iniciar")
    p.add_argument("id")
    p.add_argument("--letra", choices=list("ABCD"))
    p = sub.add_parser("produzido")
    p.add_argument("id")
    p = sub.add_parser("postado")
    p.add_argument("id")
    p.add_argument("--data", default=None)
    p = sub.add_parser("mostrar")
    p.add_argument("id")
    a = ap.parse_args()
    d = ler()
    meta = d["meta"]

    if a.cmd == "status":
        for f in FORMATOS:
            its = [x for x in d["desafios"] if x["formato"] == f]
            cont = {s: sum(x["status"] == s for x in its) for s in STATUS}
            print(f"{f:17s} " + "  ".join(f"{s} {n:2d}" for s, n in cont.items())
                  + f"   próximo nº {meta['series'][f]['proximo_numero']}")
        print("letras corretas recentes:", " ".join(meta["letras_corretas_usadas"][-8:]))
        return

    if a.cmd == "proximo":
        pend = [x for x in d["desafios"] if x["formato"] == a.formato and x["status"] == "pendente"][: a.n]
        if not pend:
            sys.exit(f"Nenhum {a.formato} pendente.")
        num = meta["series"][a.formato]["proximo_numero"]
        reservadas = []
        for k, it in enumerate(pend):
            print(json.dumps(it, ensure_ascii=False, indent=2))
            extra = f"   letras sugeridas: {' '.join(letras_sugeridas(d, reservadas))}" if a.formato in COM_LETRA else ""
            print(f"-> número {meta['series'][a.formato]['rotulo']} #{num + k:02d}{extra}\n")
            if a.formato in COM_LETRA:
                reservadas.append(letras_sugeridas(d, reservadas)[0])
        return

    it = achar(d, a.id)
    if a.cmd == "mostrar":
        print(json.dumps(it, ensure_ascii=False, indent=2))
        return
    if a.cmd == "iniciar":
        if it["status"] != "pendente":
            sys.exit(f"{a.id} já está como {it['status']} (número {it['numero']}).")
        f = it["formato"]
        if f in COM_LETRA:
            ok = letras_sugeridas(d)
            letra = a.letra or ok[0]
            if letra not in ok:
                sys.exit(f"Letra {letra} repete uma das 2 últimas ({' '.join(meta['letras_corretas_usadas'][-2:])}).")
            it["letra_correta"] = letra
            meta["letras_corretas_usadas"].append(letra)
        it["numero"] = meta["series"][f]["proximo_numero"]
        meta["series"][f]["proximo_numero"] += 1
        it["status"] = "em_producao"
        print(f"{a.id}: {meta['series'][f]['rotulo']} #{it['numero']:02d}"
              + (f", letra correta {it['letra_correta']}" if f in COM_LETRA else ""))
    elif a.cmd == "produzido":
        if it["status"] not in ("em_producao", "produzido"):
            sys.exit(f"{a.id} está como {it['status']}; rode 'iniciar' antes.")
        it["status"], it["produzido_em"] = "produzido", hoje()
        print(f"{a.id}: produzido em {it['produzido_em']}")
    elif a.cmd == "postado":
        if it["status"] not in ("produzido", "postado"):
            sys.exit(f"{a.id} está como {it['status']}; só um vídeo produzido pode ser postado.")
        it["status"], it["postado_em"] = "postado", a.data or hoje()
        print(f"{a.id}: postado em {it['postado_em']}")
    meta["atualizado_em"] = hoje()
    gravar(d)


if __name__ == "__main__":
    main()
