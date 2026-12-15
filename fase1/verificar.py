"""Fase 1: mede o critério "7 dias seguidos sem falhas" a partir de ted/execucoes.csv.

Um dia conta como bom se teve pelo menos uma execução e nenhuma falhou.
Conta os dias bons seguidos até ao dia mais recente com execuções.
"""

import csv
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

EXECUCOES = Path(__file__).resolve().parent.parent / "ted" / "execucoes.csv"


def main():
    dias = defaultdict(list)
    with open(EXECUCOES, encoding="utf-8") as f:
        for linha in csv.DictReader(f):
            dias[date.fromisoformat(linha["inicio_utc"][:10])].append(linha)

    print("| Dia | Execuções | Falhas | Novos |")
    print("|---|---:|---:|---:|")
    for d in sorted(dias):
        ex = dias[d]
        falhas = sum(e["ok"] != "1" for e in ex)
        print(f"| {d} | {len(ex)} | {falhas} | {sum(int(e['novos']) for e in ex)} |")

    seguidos, d = 0, max(dias)
    while d in dias and all(e["ok"] == "1" for e in dias[d]):
        seguidos += 1
        d -= timedelta(days=1)
    print(f"\nDias seguidos sem falhas: {seguidos} / 7 "
          + ("✅ critério cumprido" if seguidos >= 7 else "⏳ ainda não"))


if __name__ == "__main__":
    main()
