"""Fase 1: recolha diária dos anúncios de concurso portugueses do TED.

O que guarda (vai para o GitHub, texto pequeno):
- ted/anuncios/AAAA-MM-DD.jsonl : os anúncios publicados nesse dia (todos os setores),
  um JSON por linha, ordenados. Voltar a recolher o mesmo dia reescreve o mesmo ficheiro.
- ted/execucoes.csv : uma linha por execução (data, quantos recebidos, novos, ok/erro).
  É este ficheiro que mede o critério da Fase 1: 7 dias seguidos sem falhas.

O que constrói (não vai para o GitHub):
- db/ted.sqlite : tabela `anuncios`, montada a partir dos ficheiros JSONL.

Uso:
    python fase1/recolher_ted.py              # desde o último dia guardado (- 3 dias)
    python fase1/recolher_ted.py --dias 365   # carga inicial
    python fase1/recolher_ted.py --so-bd      # só reconstruir a base SQLite
"""

import argparse
import csv
import json
import sqlite3
import sys
import time
import traceback
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
PASTA_ANUNCIOS = RAIZ / "ted" / "anuncios"
EXECUCOES = RAIZ / "ted" / "execucoes.csv"
BD = RAIZ / "db" / "ted.sqlite"
URL_TED = "https://api.ted.europa.eu/v3/notices/search"

CAMPOS = [
    "publication-number", "publication-date", "notice-type", "procedure-type",
    "buyer-name", "buyer-identifier", "buyer-city", "title-proc", "classification-cpv",
    "estimated-value-proc", "estimated-value-lot", "estimated-value-cur-lot",
    "deadline-receipt-tender-date-lot", "duration-period-value-lot",
    "duration-period-unit-lot", "renewal-maximum-lot", "award-criterion-type-lot",
    "guarantee-required-lot", "guarantee-required-description-lot",
    "place-of-performance-city-lot", "document-url-lot",
]


# ---------------------------------------------------------------- recolha

def pedir_pagina(query, token=None):
    corpo = {"query": query, "fields": CAMPOS, "limit": 250, "paginationMode": "ITERATION"}
    if token:
        corpo["iterationNextToken"] = token
    for tentativa in range(8):
        r = requests.post(URL_TED, json=corpo, timeout=60)
        if r.status_code not in (429, 500, 502, 503, 504):
            break
        espera = int(r.headers.get("Retry-After", 0)) or 5 * 2**tentativa
        print(f"  TED {r.status_code}: espero {espera} s")
        time.sleep(espera)
    r.raise_for_status()
    time.sleep(1)
    return r.json()


def recolher(desde):
    query = f"buyer-country=PRT AND notice-type=cn-standard AND publication-date>={desde:%Y%m%d}"
    print(f"Pedido: {query}")
    anuncios, token, total = [], None, None
    while True:
        dados = pedir_pagina(query, token)
        total = dados.get("totalNoticeCount", total)
        lote = dados.get("notices", [])
        if not lote:
            break
        anuncios.extend(lote)
        token = dados.get("iterationNextToken")
        if not token:
            break
    if total is not None and len(anuncios) < total:
        raise RuntimeError(f"recolha incompleta: {len(anuncios)} de {total}")
    return anuncios


def guardar_jsonl(anuncios):
    """Escreve um ficheiro por dia de publicação. Devolve quantos anúncios são novos."""
    PASTA_ANUNCIOS.mkdir(parents=True, exist_ok=True)
    por_dia = defaultdict(dict)
    for a in anuncios:
        a = {k: v for k, v in a.items() if k != "links"}  # links de PDF em 24 línguas: dispensáveis
        por_dia[(a.get("publication-date") or "")[:10]][a["publication-number"]] = a
    novos = 0
    for dia, novos_do_dia in por_dia.items():
        ficheiro = PASTA_ANUNCIOS / f"{dia}.jsonl"
        existentes = {}
        if ficheiro.exists():
            for linha in ficheiro.read_text(encoding="utf-8").splitlines():
                a = json.loads(linha)
                existentes[a["publication-number"]] = a
        novos += len(set(novos_do_dia) - set(existentes))
        existentes.update(novos_do_dia)
        linhas = [json.dumps(existentes[n], ensure_ascii=False, sort_keys=True)
                  for n in sorted(existentes)]
        ficheiro.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return novos


def registar_execucao(inicio, desde, recebidos, novos, ok, erro, segundos):
    novo_ficheiro = not EXECUCOES.exists()
    EXECUCOES.parent.mkdir(parents=True, exist_ok=True)
    with open(EXECUCOES, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo_ficheiro:
            w.writerow(["inicio_utc", "desde", "recebidos", "novos", "ok", "erro", "segundos"])
        w.writerow([inicio, desde, recebidos, novos, ok, erro, segundos])


# ---------------------------------------------------------------- base SQLite

ESQUEMA = """
DROP TABLE IF EXISTS anuncios;
CREATE TABLE anuncios (
    publication_number TEXT PRIMARY KEY,
    publication_date   TEXT,   -- AAAA-MM-DD
    entidade           TEXT,
    entidade_nif       TEXT,   -- liga ao BASE (contratos.entidade_nif)
    titulo             TEXT,
    cpv_principal      TEXT,
    cpvs               TEXT,   -- lista JSON
    valor_estimado     REAL,
    prazo_propostas    TEXT,   -- AAAA-MM-DD (primeiro lote)
    duracao            TEXT,   -- ex. "12 MONTH"
    criterio           TEXT,   -- ex. "price" ou "price,quality"
    link_pecas         TEXT,
    dados              TEXT    -- resposta completa do TED (JSON)
);
CREATE INDEX idx_anuncios_data ON anuncios(publication_date);
CREATE INDEX idx_anuncios_cpv ON anuncios(cpv_principal);
"""


def primeiro(lista):
    return lista[0] if lista else None


def para_linha(a):
    nomes = a.get("buyer-name") or {}
    entidade = primeiro(nomes.get("por") or next(iter(nomes.values()), []))
    titulos = a.get("title-proc") or {}
    titulo = titulos.get("por") or next(iter(titulos.values()), None)
    cpvs = list(dict.fromkeys(a.get("classification-cpv") or []))
    valor = a.get("estimated-value-proc")
    if valor is None and a.get("estimated-value-lot"):
        valor = sum(float(v) for v in a["estimated-value-lot"])
    dur = primeiro(a.get("duration-period-value-lot") or [])
    unid = primeiro(a.get("duration-period-unit-lot") or [])
    link = primeiro(a.get("document-url-lot") or [])
    if link and "acingov.pt" in link:
        link = link.rstrip("=")  # ver Fase 0.3
    return (
        a["publication-number"],
        (a.get("publication-date") or "")[:10],
        entidade,
        primeiro(a.get("buyer-identifier") or []),
        titulo,
        primeiro(cpvs),
        json.dumps(cpvs),
        float(valor) if valor is not None else None,
        (primeiro(a.get("deadline-receipt-tender-date-lot") or []) or "")[:10] or None,
        f"{dur} {unid}" if dur else None,
        ",".join(sorted(set(a.get("award-criterion-type-lot") or []))) or None,
        link,
        json.dumps(a, ensure_ascii=False),
    )


def construir_bd():
    BD.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(BD)
    con.executescript(ESQUEMA)
    for ficheiro in sorted(PASTA_ANUNCIOS.glob("*.jsonl")):
        linhas = [para_linha(json.loads(l))
                  for l in ficheiro.read_text(encoding="utf-8").splitlines() if l]
        con.executemany("INSERT OR REPLACE INTO anuncios VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", linhas)
    con.commit()
    total = con.execute("SELECT COUNT(*) FROM anuncios").fetchone()[0]
    con.close()
    return total


# ---------------------------------------------------------------- principal

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dias", type=int, help="recolher os últimos N dias")
    p.add_argument("--so-bd", action="store_true", help="só reconstruir db/ted.sqlite")
    args = p.parse_args()

    if args.so_bd:
        print(f"Base SQLite: {construir_bd()} anúncios em {BD}")
        return

    inicio = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.time()
    if args.dias:
        desde = date.today() - timedelta(days=args.dias)
    else:
        dias = sorted(f.stem for f in PASTA_ANUNCIOS.glob("*.jsonl"))
        # 3 dias de margem: o TED às vezes publica com atraso; repetidos não contam como novos.
        desde = (date.fromisoformat(dias[-1]) - timedelta(days=3)) if dias else date.today() - timedelta(days=365)

    try:
        anuncios = recolher(desde)
        novos = guardar_jsonl(anuncios)
        registar_execucao(inicio, desde.isoformat(), len(anuncios), novos, 1, "", round(time.time() - t0, 1))
        print(f"OK: {len(anuncios)} recebidos, {novos} novos")
    except Exception as e:
        registar_execucao(inicio, desde.isoformat(), 0, 0, 0,
                          f"{type(e).__name__}: {e}"[:300], round(time.time() - t0, 1))
        traceback.print_exc()
        sys.exit(1)

    print(f"Base SQLite: {construir_bd()} anúncios em {BD}")


if __name__ == "__main__":
    main()
