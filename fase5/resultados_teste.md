# Fase 5: teste com o passado (limpeza, concursos de 2025–2026)

- Concursos avaliados: 703 (com lista de concorrentes e vencedor identificado)
- Empresas ordenadas em cada concurso: todas as que tinham histórico antes da data (≈ 861 no fim)
- Perfil de cada empresa só com concursos ANTERIORES à data; pesos escolhidos só com 2024
- Pesos usados: {'regiao': 2.0, 'regiao_recente': 0.25, 'entidade': 1.0, 'entidade_ganhou': 2.0, 'tamanho': 0.5, 'tamanho_proximo': 0.25, 'atividade': 0.5, 'sucesso': 1.0}

| Método | Posição mediana do vencedor | Top-3 | Top-10 | Top-50 | MRR |
|---|---:|---:|---:|---:|---:|
| Sistema (pesos afinados em 2024) | 7 | 34% | 59% | 84% | 0.302 |
| Sistema (pesos iniciais, à mão) | 12 | 18% | 46% | 82% | 0.179 |
| Regra: mais vitórias | 18 | 16% | 42% | 69% | 0.142 |

MRR = média de 1/posição (1 = sempre em 1.º).
