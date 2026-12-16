# Fase 3: comparação dos dois modelos Gemini nos cadernos de encargos

- Data: 16/12/2026 · 24 cadernos comuns (o `gemini-3.5-flash` esgotou a quota grátis ao 24.º de 27)
- Respostas certas: `fase3/verdade.json` (anotadas antes de ver o Gemini, desacordos conferidos no texto completo)

| Campo | flash-lite: certos | precisão | recall | flash: certos | precisão | recall |
|---|---:|---:|---:|---:|---:|---:|
| visita_obrigatoria | 24/24 | — | — | 24/24 | — | — |
| produtos_ecologicos | 23/23 | 100% | 100% | 23/23 | 100% | 100% |
| transmissao_pessoal | 19/24 | 44% | 100% | 21/24 | 57% | 100% |
| encarregado_obrigatorio | 19/24 | 78% | 100% | 22/24 | 90% | 100% |
| certificacoes_iso | 20/22 | 33% | 100% | 21/22 | 60% | 100% |
| **Total** | **105/117 (90%)** | | | **111/117 (95%)** | | |

| | flash-lite | flash |
|---|---|---|
| Tempo por caderno | 1–2 s | ~1 min |
| Quota grátis observada | sem limite atingido (27 cadernos + relatórios) | esgota em ~15–20 cadernos por dia |

Leitura: os dois nunca falham um requisito que existe (recall 100%). O flash dá menos falsos "sim"
(transmissão de pessoal 57% vs 44%; ISO 60% vs 33%), mas é ~50× mais lento e a quota grátis é curta.
