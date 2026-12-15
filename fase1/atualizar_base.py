"""Fase 1: atualização semanal do histórico BASE de limpeza (corre no GitHub Actions).

Guarda os contratos de limpeza (CPV 909*) em base/limpeza/AAAA.csv, um ficheiro por ano,
ordenado por idcontrato (texto, para o git só guardar as diferenças).
A partir destes ficheiros, fase1/carregar_base.py constrói db/base.sqlite.

Privacidade: o repositório é público. O BASE já esconde o NIF das pessoas singulares;
aqui substituímos também o NOME delas por "pessoa singular" (nos concorrentes e nos
adjudicatários). Empresas e entidades públicas ficam como estão.

Uso:
    python fase1/atualizar_base.py                 # ano atual e anterior (descarrega do dados.gov.pt)
    python fase1/atualizar_base.py --anos 2024     # anos à escolha
    python fase1/atualizar_base.py --inicial       # separa dados/base/limpeza.csv (Fase 0) por ano
"""

import argparse
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "base" / "limpeza"
CSV_FASE0 = RAIZ / "dados" / "base" / "limpeza.csv"
sys.path.insert(0, str(RAIZ / "fase0"))
from base_limpeza import COLUNAS, links_xlsx  # noqa: E402

PESSOA = "pessoa singular"


def anonimizar_concorrentes(texto):
    """Linhas sem NIF ('--Nome') são pessoas singulares: tira-se o nome."""
    if not isinstance(texto, str):
        return texto
    linhas = []
    for linha in texto.splitlines():
        linhas.append(f"--{PESSOA}" if linha.strip().startswith("--") else linha)
    return "\n".join(linhas)


def anonimizar_entidades(texto):
    """Entradas 'nifEntContrato=|descEntContrato=Nome|...' sem NIF: tira-se o nome."""
    if not isinstance(texto, str):
        return texto
    linhas = []
    for linha in texto.splitlines():
        nif = re.search(r"nifEntContrato=([^|]*)", linha)
        if not nif or not re.sub(r"\D", "", nif.group(1)):
            linha = re.sub(r"descEntContrato=[^|]*", f"descEntContrato={PESSOA}", linha)
        linhas.append(linha)
    return "\n".join(linhas)


def preparar(df):
    df = df[[c for c in COLUNAS if c in df.columns]].copy()
    df["concorrentes"] = df["concorrentes"].map(anonimizar_concorrentes)
    df["adjudicatarios"] = df["adjudicatarios"].map(anonimizar_entidades)
    return df.sort_values("idcontrato")


def gravar_ano(df, ano):
    PASTA.mkdir(parents=True, exist_ok=True)
    destino = PASTA / f"{ano}.csv"
    preparar(df).to_csv(destino, index=False, encoding="utf-8", lineterminator="\n")
    print(f"  {destino.relative_to(RAIZ)}: {len(df)} contratos")


def extrair_ano(ano, url):
    with tempfile.TemporaryDirectory() as tmp:
        ficheiro = Path(tmp) / f"contratos{ano}.xlsx"
        print(f"  a descarregar contratos{ano}.xlsx...")
        with requests.get(url, stream=True, timeout=900) as r:
            r.raise_for_status()
            with open(ficheiro, "wb") as f:
                for bloco in r.iter_content(1 << 20):
                    f.write(bloco)
        df = pd.read_excel(ficheiro, engine="calamine")
    return df[df["CPV"].astype(str).str.contains("cpvID=909", regex=False)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--anos", type=int, nargs="*")
    p.add_argument("--inicial", action="store_true")
    args = p.parse_args()

    if args.inicial:
        df = pd.read_csv(CSV_FASE0, low_memory=False)
        for ano, parte in df.groupby("Ano"):
            gravar_ano(parte, ano)
        return

    hoje = date.today().year
    anos = args.anos or [hoje - 1, hoje]
    links = links_xlsx()
    for ano in anos:
        url = links.get(f"contratos{ano}.xlsx")
        if not url:
            print(f"  contratos{ano}.xlsx ainda não existe no dados.gov.pt; salto")
            continue
        gravar_ano(extrair_ano(ano, url), ano)


if __name__ == "__main__":
    main()
