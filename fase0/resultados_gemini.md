# Fase 0.4: extração com o Gemini (anúncios de limpeza)

- Data: 15/12/2026 | Modelo: `gemini-flash-latest` | temperatura 0
- Anúncios: 10 ao acaso (semente 7); texto do PDF do anúncio em português
- Resposta certa: campos estruturados publicados pelo TED
- Tokens gastos: 73833 (≈ 7383 por anúncio)
- **Campos corretos: 78 / 78 (100%)** (o 1 "erro" inicial era da minha resposta certa: o TED diz `cost`, o Gemini disse `custo`; corrigido)
- Critério: ≥ 70% → ✅ cumprido
- "—" = o TED não tem esse campo neste anúncio (não conta).

## Por campo

| Campo | Certos | Contados | % |
|---|---:|---:|---:|
| entidade | 10 | 10 | 100% |
| cpv_principal | 10 | 10 | 100% |
| valor_estimado_eur | 10 | 10 | 100% |
| prazo_propostas | 10 | 10 | 100% |
| duracao_meses | 9 | 9 | 100% |
| criterio | 10 | 10 | 100% |
| caucao_exigida | 10 | 10 | 100% |
| caucao_percentagem | 9 | 9 | 100% |

## Detalhe

| Anúncio | Campo | TED (certo) | Gemini | |
|---|---|---|---|---|
| 449027-2026 | entidade | Unidade Local de Saúde de Santa Maria, EPE | Unidade Local de Saúde de Santa Maria, EPE | ✅ |
| 449027-2026 | cpv_principal | 90900000 | 90900000 | ✅ |
| 449027-2026 | valor_estimado_eur | 361396.15 | 361396.15 | ✅ |
| 449027-2026 | prazo_propostas | 2026-07-01 | 2026-07-01 | ✅ |
| 449027-2026 | duracao_meses | 4.0 | 4 | ✅ |
| 449027-2026 | criterio | qualidade_preco | qualidade_preco | ✅ |
| 449027-2026 | caucao_exigida | False | False | ✅ |
| 449027-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
| 191746-2026 | entidade | INESC - Instituto de Engenharia de Sistemas e Computadores | INESC - Instituto de Engenharia de Sistemas e Computadores | ✅ |
| 191746-2026 | cpv_principal | 90910000 | 90910000 | ✅ |
| 191746-2026 | valor_estimado_eur | 340000.0 | 340000 | ✅ |
| 191746-2026 | prazo_propostas | 2026-04-11 | 2026-04-11 | ✅ |
| 191746-2026 | duracao_meses | None | 36 | — |
| 191746-2026 | criterio | preco | preco | ✅ |
| 191746-2026 | caucao_exigida | False | False | ✅ |
| 191746-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
| 604750-2026 | entidade | Águas de Santo André, SA | Águas de Santo André, SA | ✅ |
| 604750-2026 | cpv_principal | 90911200 | 90911200 | ✅ |
| 604750-2026 | valor_estimado_eur | 480000.0 | 480000 | ✅ |
| 604750-2026 | prazo_propostas | 2026-09-28 | 2026-09-28 | ✅ |
| 604750-2026 | duracao_meses | 12.0 | 12 | ✅ |
| 604750-2026 | criterio | preco | preco | ✅ |
| 604750-2026 | caucao_exigida | True | True | ✅ |
| 604750-2026 | caucao_percentagem | 5.0 | 5 | ✅ |
| 32282-2026 | entidade | Instituto Pedro Nunes - Associação para a Inovação e Desenvolvimento em Ciência e Tecnologia | Instituto Pedro Nunes - Associação para a Inovação e Desenvolvimento em Ciência e Tecnologia | ✅ |
| 32282-2026 | cpv_principal | 90910000 | 90910000 | ✅ |
| 32282-2026 | valor_estimado_eur | 276000.0 | 276000 | ✅ |
| 32282-2026 | prazo_propostas | 2026-02-17 | 2026-02-17 | ✅ |
| 32282-2026 | duracao_meses | 12.0 | 12 | ✅ |
| 32282-2026 | criterio | preco | preco | ✅ |
| 32282-2026 | caucao_exigida | False | False | ✅ |
| 32282-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
| 82747-2026 | entidade | Município de Vila do Conde | Município de Vila do Conde | ✅ |
| 82747-2026 | cpv_principal | 90911200 | 90911200 | ✅ |
| 82747-2026 | valor_estimado_eur | 227789.0 | 227789 | ✅ |
| 82747-2026 | prazo_propostas | 2026-03-05 | 2026-03-05 | ✅ |
| 82747-2026 | duracao_meses | 9.0 | 9 | ✅ |
| 82747-2026 | criterio | qualidade_preco | qualidade_preco | ✅ |
| 82747-2026 | caucao_exigida | False | False | ✅ |
| 82747-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
| 107180-2026 | entidade | Águas do Norte, SA | Águas do Norte, SA | ✅ |
| 107180-2026 | cpv_principal | 90911000 | 90911000 | ✅ |
| 107180-2026 | valor_estimado_eur | 434000.0 | 434000 | ✅ |
| 107180-2026 | prazo_propostas | 2026-03-15 | 2026-03-15 | ✅ |
| 107180-2026 | duracao_meses | 24.0 | 24 | ✅ |
| 107180-2026 | criterio | custo | custo | ✅ |
| 107180-2026 | caucao_exigida | True | True | ✅ |
| 107180-2026 | caucao_percentagem | 2.0 | 2 | ✅ |
| 526606-2026 | entidade | Metropolitano de Lisboa, EPE | Metropolitano de Lisboa, EPE | ✅ |
| 526606-2026 | cpv_principal | 90910000 | 90910000 | ✅ |
| 526606-2026 | valor_estimado_eur | 2228170.0 | 2228170 | ✅ |
| 526606-2026 | prazo_propostas | 2026-08-27 | 2026-08-27 | ✅ |
| 526606-2026 | duracao_meses | 36.0 | 36 | ✅ |
| 526606-2026 | criterio | qualidade_preco | qualidade_preco | ✅ |
| 526606-2026 | caucao_exigida | True | True | ✅ |
| 526606-2026 | caucao_percentagem | None | 0 | — |
| 49676-2026 | entidade | Unidade Local de Saúde de Santa Maria, EPE | Unidade Local de Saúde de Santa Maria, EPE | ✅ |
| 49676-2026 | cpv_principal | 90921000 | 90921000 | ✅ |
| 49676-2026 | valor_estimado_eur | 7769448.6 | 7769448.6 | ✅ |
| 49676-2026 | prazo_propostas | 2026-02-19 | 2026-02-19 | ✅ |
| 49676-2026 | duracao_meses | 10.0 | 10 | ✅ |
| 49676-2026 | criterio | qualidade_preco | qualidade_preco | ✅ |
| 49676-2026 | caucao_exigida | False | False | ✅ |
| 49676-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
| 837010-2026 | entidade | Serviço de Saúde da Região Autónoma da Madeira, EPERAM | Serviço de Saúde da Região Autónoma da Madeira, EPERAM | ✅ |
| 837010-2026 | cpv_principal | 90910000 | 90910000 | ✅ |
| 837010-2026 | valor_estimado_eur | 248933.4 | 248933.4 | ✅ |
| 837010-2026 | prazo_propostas | 2026-12-15 | 2026-12-15 | ✅ |
| 837010-2026 | duracao_meses | 6.0 | 6 | ✅ |
| 837010-2026 | criterio | preco | preco | ✅ |
| 837010-2026 | caucao_exigida | False | False | ✅ |
| 837010-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
| 263922-2026 | entidade | Município de Braga | Município de Braga | ✅ |
| 263922-2026 | cpv_principal | 90911200 | 90911200 | ✅ |
| 263922-2026 | valor_estimado_eur | 329872.98 | 329872.98 | ✅ |
| 263922-2026 | prazo_propostas | 2026-05-14 | 2026-05-14 | ✅ |
| 263922-2026 | duracao_meses | 6.0 | 6 | ✅ |
| 263922-2026 | criterio | preco | preco | ✅ |
| 263922-2026 | caucao_exigida | False | False | ✅ |
| 263922-2026 | caucao_percentagem | 0.0 | 0 | ✅ |
