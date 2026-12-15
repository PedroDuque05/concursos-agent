"""Fase 5: teste com o passado da recomendação "esta empresa deve concorrer a este concurso".

Para cada concurso de limpeza (concurso público/limitado) de 2025-2026 com lista de concorrentes:
  1. constrói o perfil de TODAS as empresas só com concursos ANTERIORES à data;
  2. dá uma pontuação de adequação a cada empresa e ordena-as;
  3. vê em que posição fica a empresa que ganhou (e as que concorreram).

Pontuação (simples e explicável):
  regiao     = fração dos concursos anteriores da empresa no mesmo distrito        (peso 3)
  entidade   = 1 se já concorreu a esta entidade                                   (peso 1)
  tamanho    = 1 se o preço base está entre o mínimo e o máximo a que já concorreu (peso 1)
  atividade  = log(1 + concursos nos últimos 365 dias)                             (peso 0,5)
  sucesso    = taxa de vitória anterior                                            (peso 1)
Regra simples a bater: ordenar as empresas pelo n.º total de vitórias anteriores.

Saída: fase5/resultados_teste.md
"""

import math
import sqlite3
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
BD = RAIZ / "db" / "base.sqlite"
RESULTADOS = Path(__file__).parent / "resultados_teste.md"
INICIO_TESTE = "2025-01-01"
PESOS = {"regiao": 3, "entidade": 1, "tamanho": 1, "atividade": 0.5, "sucesso": 1}


def carregar():
    con = sqlite3.connect(BD)
    procs = con.execute("""
        SELECT p.idprocedimento, p.data_publicacao, p.entidade_nif, p.preco_base,
               (SELECT l.distrito FROM locais l JOIN contratos c USING (idcontrato)
                WHERE c.idprocedimento = p.idprocedimento
                GROUP BY l.distrito ORDER BY COUNT(*) DESC LIMIT 1)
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
        self.entidades = set()
        self.bases = []
        self.datas = []
        self.vitorias = 0

    def pontuacao(self, distrito, entidade, base, hoje):
        n = len(self.datas)
        recentes = sum(1 for d in self.datas if d >= hoje - timedelta(days=365))
        partes = {
            "regiao": self.distritos[distrito] / n if distrito else 0,
            "entidade": float(entidade in self.entidades),
            "tamanho": float(min(self.bases) <= base <= max(self.bases)),
            "atividade": math.log1p(recentes),
            "sucesso": self.vitorias / n,
        }
        return sum(PESOS[k] * v for k, v in partes.items())


def main():
    procs, conc = carregar()
    perfis = defaultdict(Perfil)
    pos_sistema, pos_regra, recall10_sis, recall10_regra, n_concorrentes = [], [], [], [], []

    for idp, data_pub, ent, base, distrito in procs:
        hoje = date.fromisoformat(data_pub)
        participantes = conc.get(idp, {})
        if data_pub >= INICIO_TESTE and participantes:
            vencedores = [n for n, g in participantes.items() if g]
            candidatos = list(perfis)
            if vencedores and len(candidatos) > 50:
                sis = {n: perfis[n].pontuacao(distrito, ent, base, hoje) for n in candidatos}
                regra = {n: perfis[n].vitorias for n in candidatos}
                ord_sis = sorted(candidatos, key=lambda n: -sis[n])
                ord_regra = sorted(candidatos, key=lambda n: -regra[n])
                rank_sis = {n: i + 1 for i, n in enumerate(ord_sis)}
                rank_regra = {n: i + 1 for i, n in enumerate(ord_regra)}
                novos = len(candidatos) + 1  # empresa sem histórico: vai para o fim
                v = vencedores[0]
                pos_sistema.append(rank_sis.get(v, novos))
                pos_regra.append(rank_regra.get(v, novos))
                top_s, top_r = set(ord_sis[:10]), set(ord_regra[:10])
                recall10_sis.append(len(top_s & set(participantes)) / len(participantes))
                recall10_regra.append(len(top_r & set(participantes)) / len(participantes))
                n_concorrentes.append(len(participantes))

        # Só depois de avaliar é que o concurso entra no histórico (sem espreitar o futuro).
        for nif, ganhou in participantes.items():
            p = perfis[nif]
            p.distritos[distrito] += 1
            p.entidades.add(ent)
            p.bases.append(base)
            p.datas.append(hoje)
            p.vitorias += ganhou

    ps, pr = np.array(pos_sistema), np.array(pos_regra)
    linhas = []
    for nome, p, rc in (("Sistema (perfil)", ps, recall10_sis), ("Regra: mais vitórias", pr, recall10_regra)):
        linhas.append(f"| {nome} | {np.median(p):.0f} | {np.mean(p <= 3):.0%} | {np.mean(p <= 10):.0%} | "
                      f"{np.mean(p <= 50):.0%} | {np.mean(rc):.0%} |")
    texto = "\n".join([
        "# Fase 5: teste com o passado (limpeza, concursos de 2025–2026)",
        "",
        f"- Concursos avaliados: {len(ps)} (com lista de concorrentes e vencedor identificado)",
        f"- Empresas ordenadas em cada concurso: todas as que tinham histórico antes da data "
        f"(≈ {len(perfis)} no fim); mediana de {np.median(n_concorrentes):.0f} concorrentes reais por concurso",
        "- Perfil de cada empresa só com concursos ANTERIORES à data",
        f"- Pesos: {PESOS}",
        "",
        "| Método | Posição mediana do vencedor | Vencedor no top-3 | top-10 | top-50 | Concorrentes reais no top-10 |",
        "|---|---:|---:|---:|---:|---:|",
        *linhas,
        "",
    ])
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
