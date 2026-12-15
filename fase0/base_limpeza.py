"""Fase 0.2: histórico de contratos de limpeza no Portal BASE.

1. Descarrega os ficheiros anuais de contratos (2012-2026) de dados.gov.pt
   para dados/base/ (só os que ainda não existem).
2. Fica só com os contratos de limpeza (algum CPV a começar por 909) e grava-os
   em dados/base/limpeza.csv (assim a parte lenta só corre uma vez).
3. Calcula o rácio preço contratual / preço base e conta os contratos
   utilizáveis (rácio entre 0,3 e 1,0). Grava a tabela em fase0/resultados_base.md.

Critério da Fase 0.2: >= 1.000 contratos utilizáveis.
"""

import time
from pathlib import Path

import pandas as pd
import requests

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "base"
CSV_LIMPEZA = PASTA / "limpeza.csv"
RESULTADOS = Path(__file__).parent / "resultados_base.md"

# Lista oficial de ficheiros do conjunto de dados (API do dados.gov.pt).
API_DATASET = (
    "https://dados.gov.pt/api/1/datasets/"
    "contratos-publicos-portal-base-impic-contratos-de-2012-a-2026/"
)

COLUNAS = [
    "idcontrato", "idprocedimento", "nAnuncio", "tipoprocedimento", "tipoContrato",
    "objectoContrato", "adjudicante", "adjudicatarios", "concorrentes",
    "dataPublicacao", "dataCelebracaoContrato", "Ano", "CPV",
    "precoBaseProcedimento", "precoContratual", "PrecoTotalEfetivo",
    "prazoExecucao", "LocalExecucao", "NUTs",
    "linkPecasProc", "IDAnuncio", "idINCM", "TipoAnuncio",  # chaves para ligar ao TED (Fase 2)
]


def links_xlsx():
    """Devolve {nome_do_ficheiro: url} para os contratosAAAA.xlsx."""
    dados = requests.get(API_DATASET, timeout=60).json()
    links = {}
    for r in dados["resources"]:
        nome = r["title"]
        if nome.startswith("contratos") and nome.endswith(".xlsx"):
            links[nome] = r["url"]
    return dict(sorted(links.items()))


def descarregar(nome, url):
    destino = PASTA / nome
    if destino.exists():
        return destino
    print(f"  a descarregar {nome}...")
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        parcial = destino.with_suffix(".parcial")
        with open(parcial, "wb") as f:
            for bloco in r.iter_content(1 << 20):
                f.write(bloco)
        parcial.rename(destino)
    return destino


def extrair_limpeza():
    """Lê cada ano e guarda só os contratos com CPV 909*."""
    PASTA.mkdir(parents=True, exist_ok=True)
    partes = []
    for nome, url in links_xlsx().items():
        ficheiro = descarregar(nome, url)
        t = time.time()
        df = pd.read_excel(ficheiro, engine="calamine")
        cols = [c for c in COLUNAS if c in df.columns]
        faltam = set(COLUNAS) - set(cols)
        limpeza = df.loc[df["CPV"].astype(str).str.contains("cpvID=909", regex=False), cols]
        print(
            f"  {nome}: {len(df):>7} contratos, {len(limpeza):>5} de limpeza "
            f"({time.time() - t:.0f} s)" + (f"  [faltam colunas: {sorted(faltam)}]" if faltam else "")
        )
        partes.append(limpeza)
    tudo = pd.concat(partes, ignore_index=True)
    tudo.to_csv(CSV_LIMPEZA, index=False, encoding="utf-8")
    return tudo


def analisar(df):
    df = df.copy()
    df["racio"] = df["precoContratual"] / df["precoBaseProcedimento"]
    tem_precos = df["precoBaseProcedimento"].gt(0) & df["precoContratual"].gt(0)
    df["utilizavel"] = tem_precos & df["racio"].between(0.3, 1.0)
    df["competitivo"] = df["tipoprocedimento"].isin(
        ["Concurso público", "Concurso limitado por prévia qualificação"]
    )

    total = len(df)
    n_precos = int(tem_precos.sum())
    n_util = int(df["utilizavel"].sum())
    util = df[df["utilizavel"]]
    n_util_comp = int(util["competitivo"].sum())
    n_igual_1 = int((util["racio"] == 1.0).sum())
    comp = util[util["competitivo"]]

    por_ano = (
        df.groupby("Ano")
        .agg(contratos=("idcontrato", "size"),
             utilizaveis=("utilizavel", "sum"))
        .join(comp.groupby("Ano").agg(
            concurso_publico=("idcontrato", "size"),
            mediana_racio=("racio", "median")))
        .fillna({"concurso_publico": 0})
    )
    por_proc = (
        util.groupby("tipoprocedimento")
        .agg(contratos=("idcontrato", "size"),
             mediana_racio=("racio", "median"),
             pct_racio_1=("racio", lambda r: (r == 1.0).mean() * 100))
        .sort_values("contratos", ascending=False)
    )

    linhas = [
        "# Fase 0.2: histórico BASE dos contratos de limpeza (CPV 909*)",
        "",
        f"- Contratos de limpeza encontrados: **{total}**",
        f"- Com preço base e preço contratual > 0: {n_precos} ({n_precos / total:.0%})",
        f"- **Utilizáveis** (rácio entre 0,3 e 1,0): **{n_util}** ({n_util / total:.0%})",
        f"  - dos quais com rácio exatamente 1,00 (sem desconto): {n_igual_1} ({n_igual_1 / n_util:.0%})",
        f"  - dos quais de concurso público ou limitado: **{n_util_comp}**",
        f"- Mediana do rácio nos concursos: **{comp['racio'].median():.3f}** "
        f"(= ganha-se, a meio, a {comp['racio'].median():.1%} do preço base)",
        "- Critério: ≥ 1.000 contratos utilizáveis → "
        + ("✅ cumprido" if n_util >= 1000 else "❌ não cumprido"),
        "",
        "## Por tipo de procedimento (só utilizáveis)",
        "",
        "| Procedimento | Contratos | Mediana do rácio | % com rácio = 1,00 |",
        "|---|---:|---:|---:|",
    ]
    for proc, r in por_proc.iterrows():
        linhas.append(f"| {proc} | {int(r.contratos)} | {r.mediana_racio:.3f} | {r.pct_racio_1:.0f}% |")
    linhas += [
        "",
        "## Por ano",
        "",
        "| Ano | Contratos de limpeza | Utilizáveis | Utilizáveis de concurso | Mediana do rácio (concurso) |",
        "|---|---:|---:|---:|---:|",
    ]
    for ano, r in por_ano.iterrows():
        med = f"{r.mediana_racio:.3f}" if pd.notna(r.mediana_racio) else "—"
        linhas.append(
            f"| {ano} | {int(r.contratos)} | {int(r.utilizaveis)} | {int(r.concurso_publico)} | {med} |"
        )
    texto = "\n".join(linhas) + "\n"
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)
    print(f"Gravado em {RESULTADOS}")


def main():
    if CSV_LIMPEZA.exists():
        print(f"A usar {CSV_LIMPEZA} (apaga-o para voltar a extrair)")
        df = pd.read_csv(CSV_LIMPEZA)
    else:
        print("A extrair os contratos de limpeza de todos os anos (demora)...")
        df = extrair_limpeza()
    analisar(df)


if __name__ == "__main__":
    main()
