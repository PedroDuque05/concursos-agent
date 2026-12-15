"""Fase 4: prever o rácio preço contratual / preço base nos concursos de limpeza.

Dados: db/base.sqlite, tabela procedimentos (competitivo = 1, utilizavel = 1).
Divisão no tempo: treino = anos <= 2024; teste = 2025-2026 (nunca vistos no treino).
Só variáveis conhecidas ANTES do concurso fechar (o n.º de concorrentes NÃO entra).

Regras simples a bater (calculadas só com o treino):
  A. mediana geral
  B. mediana por CPV principal
  C. mediana da entidade nos concursos ANTERIORES (se >= 3), senão a mediana geral
Modelo: HistGradientBoostingRegressor com perda de erro absoluto.

Métrica: erro absoluto médio (MAE) do rácio no teste. Também em euros e em %.
Saída: fase4/resultados_preco.md
"""

import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

RAIZ = Path(__file__).resolve().parent.parent
BD = RAIZ / "db" / "base.sqlite"
RESULTADOS = Path(__file__).parent / "resultados_preco.md"
ANO_TESTE = 2025
MIN_HIST = 3

TIPOS = [
    ("município", r"munic[íi]pio|c[âa]mara municipal|junta de freguesia|freguesia"),
    ("saúde", r"hospital|sa[úu]de|uls\b|centro hospitalar|instituto portugu[êe]s de oncologia|ars\b"),
    ("ensino", r"universidade|polit[ée]cnico|escola|agrupamento|faculdade|instituto superior|iscte"),
    ("defesa/segurança", r"ex[ée]rcito|for[çc]a a[ée]rea|marinha|guarda nacional|pol[íi]cia|defesa"),
    ("empresa pública", r"\bs\.?a\.?\b|e\.?p\.?e\.?|e\.?m\.?\b|empresa|metropolitano|transportes"),
]


def tipo_entidade(nome):
    nome = (nome or "").lower()
    for tipo, padrao in TIPOS:
        if re.search(padrao, nome):
            return tipo
    return "outro"


def carregar():
    con = sqlite3.connect(BD)
    df = pd.read_sql("""
        SELECT p.idprocedimento, p.entidade_nif, p.entidade, p.data_publicacao, p.ano,
               p.cpv_principal, p.preco_base, p.racio,
               (SELECT MAX(c.prazo_dias) FROM contratos c WHERE c.idprocedimento = p.idprocedimento) AS prazo_dias,
               (SELECT l.distrito FROM locais l JOIN contratos c USING (idcontrato)
                WHERE c.idprocedimento = p.idprocedimento
                GROUP BY l.distrito ORDER BY COUNT(*) DESC LIMIT 1) AS distrito
        FROM procedimentos p
        WHERE p.competitivo = 1 AND p.utilizavel = 1
        ORDER BY p.data_publicacao, p.idprocedimento""", con)
    con.close()
    df["tipo_entidade"] = df["entidade"].map(tipo_entidade)
    df["log_base"] = np.log10(df["preco_base"])
    df["cpv4"] = df["cpv_principal"].str[:5]

    # Histórico da entidade só com concursos ANTERIORES (sem espreitar o futuro).
    med, n = [], []
    vistos = {}
    for nif, racio in zip(df["entidade_nif"], df["racio"]):
        anteriores = vistos.get(nif, [])
        med.append(np.median(anteriores) if anteriores else np.nan)
        n.append(len(anteriores))
        vistos.setdefault(nif, []).append(racio)
    df["hist_mediana"] = med
    df["hist_n"] = n
    return df


def mae(y, p):
    return float(np.mean(np.abs(y - p)))


def main():
    df = carregar()
    treino, teste = df[df["ano"] < ANO_TESTE], df[df["ano"] >= ANO_TESTE]
    y = teste["racio"].to_numpy()

    previsoes = {}
    geral = treino["racio"].median()
    previsoes["A. Mediana geral"] = np.full(len(teste), geral)
    por_cpv = treino.groupby("cpv_principal")["racio"].median()
    previsoes["B. Mediana por CPV"] = teste["cpv_principal"].map(por_cpv).fillna(geral).to_numpy()
    previsoes["C. Mediana da entidade (≥3), senão geral"] = np.where(
        teste["hist_n"] >= MIN_HIST, teste["hist_mediana"], geral)

    colunas = ["log_base", "prazo_dias", "ano", "hist_mediana", "hist_n",
               "distrito", "tipo_entidade", "cpv4"]
    categoricas = ["distrito", "tipo_entidade", "cpv4"]
    X = df[colunas].copy()
    for c in categoricas:
        X[c] = X[c].fillna("?").astype("category")
    Xtr, Xte = X.loc[treino.index], X.loc[teste.index]
    modelo = HistGradientBoostingRegressor(
        loss="absolute_error", max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
        min_samples_leaf=30, categorical_features="from_dtype", random_state=0)
    modelo.fit(Xtr, treino["racio"])
    previsoes["Modelo ML (gradient boosting)"] = modelo.predict(Xte)

    base_teste = teste["preco_base"].to_numpy()
    linhas = []
    for nome, p in previsoes.items():
        erro_eur = np.abs(y - p) * base_teste
        linhas.append((nome, mae(y, p), float(np.median(erro_eur)),
                       float(np.mean(np.abs(y - p) <= 0.05))))
    referencia = min(m for n, m, *_ in linhas if not n.startswith("Modelo"))
    melhor_regra = min((l for l in linhas if not l[0].startswith("Modelo")), key=lambda l: l[1])[0]

    # Erro por tamanho do concurso (modelo vs melhor regra).
    faixas = pd.cut(teste["preco_base"], [0, 2e5, 5e5, 1e6, np.inf],
                    labels=["< 200 mil €", "200–500 mil €", "0,5–1 M€", "> 1 M€"])
    por_faixa = []
    for faixa in faixas.cat.categories:
        m = (faixas == faixa).to_numpy()
        por_faixa.append(f"| {faixa} | {m.sum()} | {np.median(y[m]):.3f} | "
                         f"{mae(y[m], previsoes[melhor_regra][m]):.3f} | "
                         f"{mae(y[m], previsoes['Modelo ML (gradient boosting)'][m]):.3f} |")

    ml = next(l for l in linhas if l[0].startswith("Modelo"))
    ganho = (referencia - ml[1]) / referencia
    texto = "\n".join([
        "# Fase 4: previsão do rácio preço contratual / preço base (limpeza)",
        "",
        f"- Concursos: {len(df)} (treino até 2024: {len(treino)}; teste 2025–2026: {len(teste)})",
        f"- Mediana geral no treino: {geral:.3f}",
        "- Variáveis do modelo: log(preço base), duração, ano, histórico ANTERIOR da entidade "
        "(mediana e n.º de concursos), distrito, tipo de entidade, CPV (5 dígitos)",
        f"- **Melhor regra simples: {melhor_regra} (MAE {referencia:.4f})**",
        f"- **Modelo ML: MAE {ml[1]:.4f} → {'bate' if ml[1] < referencia else 'NÃO bate'} a melhor regra "
        f"({ganho:+.1%})**",
        "",
        "| Método | MAE do rácio | Erro mediano em € | % com erro ≤ 0,05 |",
        "|---|---:|---:|---:|",
        *[f"| {n} | {m:.4f} | {f'{e:,.0f}'.replace(',', '.')} € | {a:.0%} |" for n, m, e, a in linhas],
        "",
        "## Por tamanho do concurso (teste)",
        "",
        f"| Preço base | Concursos | Rácio mediano real | MAE {melhor_regra[:2]} | MAE modelo |",
        "|---|---:|---:|---:|---:|",
        *por_faixa,
        "",
    ])
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
