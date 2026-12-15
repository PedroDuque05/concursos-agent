"""Fase 5: teste com o passado da recomendação "esta empresa deve concorrer a este concurso".

Para cada concurso de limpeza (concurso público/limitado) com lista de concorrentes:
  1. constrói o perfil de TODAS as empresas só com concursos ANTERIORES à data;
  2. calcula componentes de adequação para cada empresa e soma-as com pesos;
  3. vê em que posição fica a empresa que ganhou.

Componentes (todas entre 0 e ~1, exceto atividade):
  regiao            fração dos concursos anteriores da empresa no mesmo distrito
  regiao_recente    o mesmo, só nos últimos 2 anos
  entidade          já concorreu a esta entidade (0/1)
  entidade_ganhou   já ganhou um concurso desta entidade (0/1)
  tamanho           preço base entre o mínimo e o máximo a que já concorreu (0/1)
  tamanho_proximo   proximidade ao tamanho típico (gaussiana em log10, desvio 0,3)
  atividade         log(1 + concursos nos últimos 365 dias)
  sucesso           taxa de vitória anterior

Pesos: os de fase5/pesos.json (afinados em 2024 por fase5/afinar.py); senão os iniciais.
Regra simples a bater: ordenar pelo n.º total de vitórias anteriores.
Teste: concursos de 2025-2026 (nunca usados para escolher os pesos).

Saída: fase5/resultados_teste.md
"""

import json
import math
import sqlite3
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
BD = RAIZ / "db" / "base.sqlite"
RESULTADOS = Path(__file__).parent / "resultados_teste.md"
FICHEIRO_PESOS = Path(__file__).parent / "pesos.json"
INICIO_TESTE = "2025-01-01"

COMPONENTES = ["regiao", "regiao_recente", "entidade", "entidade_ganhou",
               "tamanho", "tamanho_proximo", "atividade", "sucesso"]
PESOS_INICIAIS = {"regiao": 3, "regiao_recente": 0, "entidade": 1, "entidade_ganhou": 0,
                  "tamanho": 1, "tamanho_proximo": 0, "atividade": 0.5, "sucesso": 1}


def pesos_atuais():
    if FICHEIRO_PESOS.exists():
        return json.loads(FICHEIRO_PESOS.read_text(encoding="utf-8"))["pesos"]
    return dict(PESOS_INICIAIS)


PESOS = pesos_atuais()


def carregar():
    con = sqlite3.connect(BD)
    procs = con.execute("""
        SELECT p.idprocedimento, p.data_publicacao, p.entidade_nif, p.preco_base, p.distrito
        FROM procedimentos p
        WHERE p.competitivo = 1 AND p.preco_base > 0
        ORDER BY p.data_publicacao, p.idprocedimento""").fetchall()
    conc = defaultdict(dict)  # idprocedimento -> {nif: ganhou}
    for idp, nif, ganhou in con.execute("""
            SELECT c.idprocedimento, k.nif, MAX(k.ganhou)
            FROM concorrentes k JOIN contratos c USING (idcontrato)
            WHERE k.nif IS NOT NULL GROUP BY c.idprocedimento, k.nif"""):
        conc[idp][nif] = ganhou
    con.close()
    return procs, conc


class Perfil:
    def __init__(self):
        self.distritos = Counter()
        self.historico = []          # (data, distrito)
        self.entidades = set()
        self.entidades_ganhas = set()
        self.bases = []
        self.log_bases = []
        self.datas = []
        self.vitorias = 0

    def adicionar(self, distrito, entidade, base, data, ganhou):
        self.distritos[distrito] += 1
        self.historico.append((data, distrito))
        self.entidades.add(entidade)
        if ganhou:
            self.entidades_ganhas.add(entidade)
        self.bases.append(base)
        self.log_bases.append(math.log10(base))
        self.datas.append(data)
        self.vitorias += ganhou

    def componentes(self, distrito, entidade, base, hoje):
        n = len(self.datas)
        ha2anos = hoje - timedelta(days=730)
        recentes2 = [d for dt, d in self.historico if dt >= ha2anos]
        recentes1 = sum(1 for d in self.datas if d >= hoje - timedelta(days=365))
        tipico = float(np.median(self.log_bases))
        lb = math.log10(base) if base and base > 0 else tipico
        return np.array([
            self.distritos[distrito] / n if distrito else 0.0,
            (recentes2.count(distrito) / len(recentes2)) if (distrito and recentes2) else 0.0,
            float(entidade in self.entidades),
            float(entidade in self.entidades_ganhas),
            float(min(self.bases) <= (base or 0) <= max(self.bases)),
            math.exp(-((lb - tipico) ** 2) / (2 * 0.3 ** 2)),
            math.log1p(recentes1),
            self.vitorias / n,
        ])

    def pontuacao(self, distrito, entidade, base, hoje, pesos=None):
        pesos = pesos or PESOS
        w = np.array([pesos.get(c, 0) for c in COMPONENTES])
        return float(self.componentes(distrito, entidade, base, hoje) @ w)


def matrizes(procs, conc, inicio, fim, min_empresas=50):
    """Para cada concurso entre inicio e fim: (matriz componentes [empresas x k], índice do vencedor,
    vitórias anteriores de cada empresa, índices dos concorrentes reais). Perfis só do passado."""
    perfis = defaultdict(Perfil)
    saida = []
    for idp, data_pub, ent, base, distrito in procs:
        hoje = date.fromisoformat(data_pub)
        participantes = conc.get(idp, {})
        if inicio <= data_pub < fim and participantes:
            vencedores = [n for n, g in participantes.items() if g]
            nifs = list(perfis)
            if vencedores and len(nifs) > min_empresas:
                M = np.array([perfis[n].componentes(distrito, ent, base, hoje) for n in nifs])
                indice = {n: i for i, n in enumerate(nifs)}
                saida.append((M, indice.get(vencedores[0]),
                              np.array([perfis[n].vitorias for n in nifs]),
                              [indice[n] for n in participantes if n in indice]))
        for nif, ganhou in participantes.items():
            perfis[nif].adicionar(distrito, ent, base, hoje, ganhou)
    return saida, len(perfis)


def posicoes(dados, w=None, regra=False):
    """Posição do vencedor em cada concurso (vencedor sem histórico = último lugar)."""
    pos = []
    for M, iv, vit, _ in dados:
        s = vit.astype(float) if regra else M @ w
        if iv is None:
            pos.append(len(s) + 1)
        else:
            pos.append(1 + int(np.sum(s > s[iv])))
    return np.array(pos)


def metricas(p):
    return {"mediana": float(np.median(p)), "top3": float(np.mean(p <= 3)), "top10": float(np.mean(p <= 10)),
            "top50": float(np.mean(p <= 50)), "mrr": float(np.mean(1 / p))}


def main():
    procs, conc = carregar()
    dados, n_emp = matrizes(procs, conc, INICIO_TESTE, "9999")
    w_ini = np.array([PESOS_INICIAIS[c] for c in COMPONENTES])
    w = np.array([PESOS.get(c, 0) for c in COMPONENTES])
    linhas = []
    for nome, p in (("Sistema (pesos afinados em 2024)", posicoes(dados, w)),
                    ("Sistema (pesos iniciais, à mão)", posicoes(dados, w_ini)),
                    ("Regra: mais vitórias", posicoes(dados, regra=True))):
        m = metricas(p)
        linhas.append(f"| {nome} | {m['mediana']:.0f} | {m['top3']:.0%} | {m['top10']:.0%} | "
                      f"{m['top50']:.0%} | {m['mrr']:.3f} |")
    texto = "\n".join([
        "# Fase 5: teste com o passado (limpeza, concursos de 2025–2026)",
        "",
        f"- Concursos avaliados: {len(dados)} (com lista de concorrentes e vencedor identificado)",
        f"- Empresas ordenadas em cada concurso: todas as que tinham histórico antes da data (≈ {n_emp} no fim)",
        "- Perfil de cada empresa só com concursos ANTERIORES à data; pesos escolhidos só com 2024",
        f"- Pesos usados: {PESOS}",
        "",
        "| Método | Posição mediana do vencedor | Top-3 | Top-10 | Top-50 | MRR |",
        "|---|---:|---:|---:|---:|---:|",
        *linhas,
        "",
        "MRR = média de 1/posição (1 = sempre em 1.º).",
        "",
    ])
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
