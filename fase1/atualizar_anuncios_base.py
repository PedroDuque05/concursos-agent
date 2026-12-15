"""Fase 1: anúncios nacionais de limpeza (Portal BASE / Diário da República), todas as semanas.

O TED só tem os concursos acima dos limiares europeus. Os concursos nacionais (mais pequenos,
os das PME) estão no conjunto "Anúncios" do BASE no dados.gov.pt, atualizado à semana.
Em 2026: 456 concursos de limpeza no BASE, 250 deles (55%) não estão no TED.

Guarda base/anuncios/AAAA.jsonl: anúncios de procedimento com algum CPV 909*, um por linha,
ordenados pelo n.º do Diário da República (IdIncm).

Uso:
    python fase1/atualizar_anuncios_base.py            # ano atual
    python fase1/atualizar_anuncios_base.py --anos 2025 2026
"""

import argparse
import json
from datetime import date
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "base" / "anuncios"
API = "https://dados.gov.pt/api/1/datasets/contratos-publicos-portal-base-impic-anuncios-de-2012-a-2026/"
TIPOS = {"Anúncio de procedimento", "Anúncio de concurso urgente"}


def links_json():
    dados = requests.get(API, timeout=60).json()
    return {r["title"]: r["url"] for r in dados["resources"]
            if r["title"].startswith("anuncios") and r["title"].endswith(".json")}


def e_limpeza(a):
    return a.get("tipoActo") in TIPOS and any(c.startswith("909") for c in a.get("CPVs") or [])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--anos", type=int, nargs="*")
    args = p.parse_args()
    anos = args.anos or [date.today().year]
    links = links_json()
    PASTA.mkdir(parents=True, exist_ok=True)
    for ano in anos:
        url = links.get(f"anuncios{ano}.json")
        if not url:
            print(f"  anuncios{ano}.json ainda não existe; salto")
            continue
        print(f"  a descarregar anuncios{ano}.json...")
        todos = requests.get(url, timeout=900).json()
        limpeza = sorted((a for a in todos if e_limpeza(a)), key=lambda a: str(a.get("IdIncm")))
        destino = PASTA / f"{ano}.jsonl"
        destino.write_text("".join(json.dumps(a, ensure_ascii=False, sort_keys=True) + "\n" for a in limpeza),
                           encoding="utf-8")
        ultima = max((a["dataPublicacao"] for a in limpeza), default="—")
        print(f"  {destino.relative_to(RAIZ)}: {len(limpeza)} anúncios de limpeza de {len(todos)} (último: {ultima})")


if __name__ == "__main__":
    main()
