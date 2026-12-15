"""Fase 5: afinar os pesos da recomendação usando SÓ 2024 (validação).

Subida por coordenadas: começa nos pesos iniciais e, componente a componente, experimenta
valores de uma grelha e fica com o que dá melhor MRR (média de 1/posição do vencedor) em 2024.
Repete até não melhorar. O teste (2025-2026) não é usado aqui.

Saída: fase5/pesos.json (lido por teste_passado.py e relatorio_empresa.py)
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from teste_passado import (COMPONENTES, FICHEIRO_PESOS, PESOS_INICIAIS, carregar,  # noqa: E402
                           matrizes, metricas, posicoes)

GRELHA = [0, 0.25, 0.5, 1, 2, 3, 5]


def main():
    procs, conc = carregar()
    validacao, _ = matrizes(procs, conc, "2024-01-01", "2025-01-01")
    print(f"Concursos de validação (2024): {len(validacao)}")

    w = np.array([PESOS_INICIAIS[c] for c in COMPONENTES], dtype=float)
    melhor = metricas(posicoes(validacao, w))["mrr"]
    print(f"Pesos iniciais: MRR {melhor:.4f}")
    for ronda in range(4):
        mudou = False
        for i, comp in enumerate(COMPONENTES):
            for v in GRELHA:
                if v == w[i]:
                    continue
                w2 = w.copy()
                w2[i] = v
                if not w2.any():
                    continue
                mrr = metricas(posicoes(validacao, w2))["mrr"]
                if mrr > melhor + 1e-4:
                    melhor, w, mudou = mrr, w2, True
                    print(f"  ronda {ronda + 1}: {comp} = {v} → MRR {mrr:.4f}")
        if not mudou:
            break

    m_ini = metricas(posicoes(validacao, np.array([PESOS_INICIAIS[c] for c in COMPONENTES], dtype=float)))
    m_fim = metricas(posicoes(validacao, w))
    m_regra = metricas(posicoes(validacao, regra=True))
    pesos = {c: float(x) for c, x in zip(COMPONENTES, w)}
    FICHEIRO_PESOS.write_text(json.dumps({
        "pesos": pesos,
        "afinado_em": "2024 (validação)",
        "validacao_2024": {"iniciais": m_ini, "afinados": m_fim, "regra_mais_vitorias": m_regra},
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    for nome, m in (("iniciais", m_ini), ("afinados", m_fim), ("regra", m_regra)):
        print(f"2024 {nome:<9}: mediana {m['mediana']:.0f} · top-3 {m['top3']:.0%} · top-10 {m['top10']:.0%} "
              f"· top-50 {m['top50']:.0%} · MRR {m['mrr']:.3f}")
    print(f"Pesos: {pesos}")


if __name__ == "__main__":
    main()
