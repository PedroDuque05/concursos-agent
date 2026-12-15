# Fase 4: previsão do rácio preço contratual / preço base (limpeza)

- Concursos: 3386 (treino até 2024: 2540; teste 2025–2026: 846)
- Mediana geral no treino: 0.894
- Variáveis do modelo: log(preço base), duração, ano, histórico ANTERIOR da entidade (mediana e n.º de concursos), distrito, tipo de entidade, CPV (5 dígitos)
- **Melhor regra simples: B. Mediana por CPV (MAE 0.1018)**
- **Modelo ML: MAE 0.0974 → bate a melhor regra (+4.3%)**

| Método | MAE do rácio | Erro mediano em € | % com erro ≤ 0,05 |
|---|---:|---:|---:|
| A. Mediana geral | 0.1067 | 11.308 € | 31% |
| B. Mediana por CPV | 0.1018 | 10.819 € | 33% |
| C. Mediana da entidade (≥3), senão geral | 0.1068 | 11.595 € | 34% |
| Modelo ML (gradient boosting) | 0.0974 | 10.968 € | 36% |

## Por tamanho do concurso (teste)

| Preço base | Concursos | Rácio mediano real | MAE B. | MAE modelo |
|---|---:|---:|---:|---:|
| < 200 mil € | 483 | 0.886 | 0.097 | 0.094 |
| 200–500 mil € | 191 | 0.890 | 0.104 | 0.097 |
| 0,5–1 M€ | 83 | 0.864 | 0.107 | 0.104 |
| > 1 M€ | 89 | 0.875 | 0.118 | 0.109 |
