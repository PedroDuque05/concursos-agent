# Fase 3: Gemini nos cadernos de encargos (limpeza, acingov)

- Data: 15/12/2026 | Modelo: `gemini-3.5-flash-lite` | temperatura 0
- Cadernos: 27 (respostas certas em fase3/verdade.json, anotadas antes de ver o Gemini)
- Tokens gastos nesta execução: 0
- **Campos certos: 119 / 132 (90%)**

VP = sim e sim; FP = Gemini diz sim, certo é não; FN = Gemini diz não, certo é sim; VN = não e não.
Na lista ISO conta-se norma a norma.

| Campo | VP | FP | FN | VN | Precisão | Recall |
|---|---:|---:|---:|---:|---:|---:|
| visita_obrigatoria | 0 | 0 | 0 | 27 | — | — |
| produtos_ecologicos | 7 | 0 | 0 | 19 | 100% | 100% |
| transmissao_pessoal | 5 | 6 | 0 | 16 | 45% | 100% |
| encarregado_obrigatorio | 20 | 5 | 0 | 2 | 80% | 100% |
| certificacoes_iso | 3 | 6 | 0 | 22 | 33% | 100% |

## Desacordos (a rever)

| Caderno | Campo | Resposta certa | Gemini |
|---|---|---|---|
| 104514-2026 | transmissao_pessoal | False | True |
| 177872-2026 | transmissao_pessoal | False | True |
| 426127-2026 | transmissao_pessoal | False | True |
| 582690-2026 | transmissao_pessoal | False | True |
| 739087-2026 | transmissao_pessoal | False | True |
| 862094-2026 | transmissao_pessoal | False | True |
| 122384-2026 | encarregado_obrigatorio | False | True |
| 236555-2026 | encarregado_obrigatorio | False | True |
| 355649-2026 | encarregado_obrigatorio | False | True |
| 426127-2026 | encarregado_obrigatorio | False | True |
| 533405-2026 | encarregado_obrigatorio | False | True |
| 5721-2026 | certificacoes_iso | [] | ['9001', '14001', '45001', '22000'] |
| 739087-2026 | certificacoes_iso | [] | ['9001', '14001'] |
