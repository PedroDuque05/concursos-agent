"""Fase 3, passo 1: juntar 30 cadernos de encargos de limpeza (acingov) e tirar o texto.

1. Escolhe 30 anúncios de limpeza do TED com peças na acingov (ao acaso, semente fixa).
2. Descarrega o ZIP das peças para dados/cadernos/<anúncio>/ (se ainda não existir).
3. Abre o ZIP (e ZIPs dentro do ZIP) e encontra o caderno de encargos pelo nome do ficheiro.
4. Tira o texto com pdfplumber e grava dados/cadernos/<anúncio>/caderno.txt.
5. Grava o inventário em fase3/inventario.md (páginas, caracteres, se é digitalizado).

Os ficheiros descarregados são tratados como dados: nunca são executados.
"""

import io
import random
import re
import sqlite3
import time
import zipfile
from pathlib import Path

import pdfplumber
import requests

RAIZ = Path(__file__).resolve().parent.parent
BD_TED = RAIZ / "db" / "ted.sqlite"
PASTA = RAIZ / "dados" / "cadernos"
INVENTARIO = Path(__file__).parent / "inventario.md"
N = 30
SEMENTE = 3
NAVEGADOR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

PADRAO_NAO = re.compile(r"anexo|minuta|planta|deucp|espd|mapa", re.I)


def descarregar(num, link):
    pasta = PASTA / num
    zips = list(pasta.glob("*.zip")) if pasta.exists() else []
    if zips:
        return zips[0]
    pasta.mkdir(parents=True, exist_ok=True)
    r = requests.get("https://" + link if not link.startswith("http") else link,
                     headers=NAVEGADOR, timeout=300)
    r.raise_for_status()
    destino = pasta / "pecas.zip"
    destino.write_bytes(r.content)
    time.sleep(2)
    return destino


def pdfs_do_zip(dados, prefixo=""):
    """Devolve [(nome, bytes)] de todos os PDF, abrindo também ZIPs dentro do ZIP."""
    saida = []
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        for nome in z.namelist():
            baixo = nome.lower()
            if baixo.endswith(".pdf"):
                saida.append((prefixo + nome, z.read(nome)))
            elif baixo.endswith(".zip"):
                try:
                    saida += pdfs_do_zip(z.read(nome), prefixo + nome + "/")
                except zipfile.BadZipFile:
                    pass
    return saida


def escolher_ce(pdfs):
    # 1.º "caderno" no nome (mesmo que diga "anexo": ex. "ANEXO_E_Caderno_Encargos");
    # 2.º a sigla CE isolada (ex. "1_CE.pdf", "1_CE_74CPI.pdf"), sem ser anexo/planta/etc.
    candidatos = [(n, b) for n, b in pdfs if re.search(r"caderno", Path(n).name, re.I)]
    if not candidatos:
        candidatos = [(n, b) for n, b in pdfs
                      if re.search(r"(^|[^a-z])ce([^a-z]|$)", Path(n).name, re.I)
                      and not PADRAO_NAO.search(Path(n).name)]
    if not candidatos:
        return None
    return max(candidatos, key=lambda x: len(x[1]))  # o maior: o CE costuma ser o documento principal


def main():
    con = sqlite3.connect(BD_TED)
    anuncios = con.execute("""
        SELECT publication_number, link_pecas FROM anuncios
        WHERE cpvs LIKE '%"909%' AND link_pecas LIKE '%acingov.pt/acingovprod%'
        ORDER BY publication_number""").fetchall()
    con.close()
    random.seed(SEMENTE)
    amostra = random.sample(anuncios, min(N, len(anuncios)))

    linhas, ok, digitalizados = [], 0, 0
    for i, (num, link) in enumerate(amostra, 1):
        try:
            zip_ = descarregar(num, link)
            pdfs = pdfs_do_zip(zip_.read_bytes())
            ce = escolher_ce(pdfs)
            if not ce:
                linhas.append(f"| {num} | {len(pdfs)} | — | — | — | CE não encontrado pelo nome |")
                print(f"{i:>2}. {num}: CE não encontrado ({len(pdfs)} PDF)")
                continue
            nome, dados = ce
            with pdfplumber.open(io.BytesIO(dados)) as pdf:
                paginas = len(pdf.pages)
                texto = "\n".join(p.extract_text() or "" for p in pdf.pages)
            (PASTA / num / "caderno.txt").write_text(texto, encoding="utf-8")
            por_pagina = len(texto) / max(paginas, 1)
            digital = por_pagina < 200
            digitalizados += digital
            ok += not digital
            estado = "⚠️ digitalizado (sem texto)" if digital else "✅ texto"
            linhas.append(f"| {num} | {len(pdfs)} | {Path(nome).name[:50]} | {paginas} | {len(texto):,} | {estado} |")
            print(f"{i:>2}. {num}: {Path(nome).name[:50]} · {paginas} pág · {len(texto):,} car · {estado}")
        except Exception as e:  # noqa: BLE001
            linhas.append(f"| {num} | — | — | — | — | erro: {type(e).__name__} |")
            print(f"{i:>2}. {num}: erro {type(e).__name__}: {e}")

    texto = "\n".join([
        "# Fase 3: inventário dos cadernos de encargos (acingov, limpeza)",
        "",
        f"- Amostra: {len(amostra)} anúncios (semente {SEMENTE}) de {len(anuncios)} na acingov",
        f"- **Com texto extraível: {ok} / {len(amostra)}**; digitalizados: {digitalizados}",
        "",
        "| Anúncio | PDF no ZIP | Caderno de encargos | Páginas | Caracteres | Estado |",
        "|---|---:|---|---:|---:|---|",
        *linhas,
        "",
    ])
    INVENTARIO.write_text(texto, encoding="utf-8")
    print(f"\nCom texto: {ok} / {len(amostra)}; digitalizados: {digitalizados}")


if __name__ == "__main__":
    main()
