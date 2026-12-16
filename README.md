# Agente de Concursos Públicos · Limpeza

Sistema que lê todos os dias os concursos públicos portugueses de **serviços de limpeza**,
cruza-os com o histórico de contratos públicos e diz a uma empresa **onde vale a pena concorrer,
a que preço se costuma ganhar e que requisitos o caderno de encargos impõe**.

**Página web:** https://concursos-agent-ttaosnb5fu3fsuc6xbfy5t.streamlit.app/

Só usa dados públicos e serviços gratuitos. Corre sozinho no GitHub Actions.

---

## O problema

Uma PME de limpeza que vende ao Estado tem de decidir, todas as semanas, a que concursos
concorrer. Há cerca de **5 concursos de limpeza por semana** só acima dos limiares europeus,
cada um com um caderno de encargos de **~40 páginas**, e a margem depende de acertar no preço.

## O que o sistema faz

| Camada | O que faz | Como |
|---|---|---|
| 1. Dados | Recolhe os anúncios do TED todos os dias (concursos acima dos limiares UE), os anúncios nacionais do Diário da República e o histórico de contratos do Portal BASE todas as semanas | GitHub Actions, API TED v3, dados.gov.pt |
| 2. Ligação | Liga cada anúncio ao contrato que dele resultou (quem ganhou, por quanto) | link das peças + NIF da entidade e preço base |
| 3. IA nos cadernos | Lê o caderno de encargos e extrai requisitos (ISO, transmissão de pessoal, produtos ecológicos, encarregado, visita obrigatória) | Gemini (tier gratuito), saída JSON com esquema |
| 4. Preço | Prevê o rácio preço contratual ÷ preço base | gradient boosting, só com variáveis conhecidas antes do concurso |
| 5. Decisão | Para uma empresa (NIF): concorrer / avaliar / não concorrer, com o porquê | perfil público da empresa no BASE (regiões, tamanhos, entidades, sucesso) |
| 6. Produto | Relatório por empresa e lista diária de concursos abertos | Streamlit |

## Resultados medidos

Cada parte foi comparada com uma regra simples, em dados que o modelo nunca viu.

| Parte | Métrica | Sistema | Regra simples |
|---|---|---:|---:|
| Ligação TED ↔ BASE | anúncios ligados ao contrato (180 com prazo há > 120 dias) | **79%** | — |
| Cobertura | concursos de limpeza de 2026 vistos (TED + nacionais) vs. só TED | **456** | 206 (55% ficavam de fora) |
| Extração de anúncios (Gemini) | campos certos em 10 anúncios | 78/78 | — |
| Requisitos dos cadernos (Gemini) | campos certos em 24 cadernos anotados à mão: Flash-Lite 90%, Flash 95%, combinação usada (Flash confirma os "sim" do Flash-Lite) | **92%** | — |
| Preço | erro médio do rácio, 846 concursos de 2025–2026 | **0,097** | 0,102 (mediana por CPV) |
| Recomendação | posição mediana do vencedor real entre ~860 empresas, 703 concursos de 2025–2026 | **7.ª** | 18.ª (mais vitórias) |
| Recomendação | vencedor real no top-3 | **34%** | 16% |
| Recomendação | chance de ganhar de quem o sistema põe em 1.º, se concorrer | **30%** | 15% (média de um concorrente) |

**Exemplo real.** Concurso do Instituto Superior Técnico (TED 300566-2026), preço base
676.212 €. A regra "preço base × mediana" previa ≈ 580.900 €; o contrato foi celebrado por
588.420 € (erro de 1,3%).

## O que aprendi com os dados (e corrigi)

- **Lotes:** o BASE repete o preço base do concurso inteiro em cada lote. Calcular o rácio por
  contrato dava descontos falsos (ex.: 0,28 e 0,57 em vez de 0,854). O rácio certo é por procedimento.
- **Ajustes diretos:** 71% têm rácio 1,00 (sem concorrência); só os concursos públicos servem para prever preço.
- **IA:** o modelo rápido não falha nenhum requisito (recall 100%), mas dá falsos "sim":
  inventou cláusulas de transmissão de pessoal em 3 cadernos e confundiu certificações da
  entidade com exigências ao concorrente. Por isso o relatório diz "a confirmar no caderno".
- **Afinação sem batota:** os pesos da recomendação foram escolhidos só com 2024 (top-3 de 22% para 35%) e medidos uma vez em 2025–2026 (34%). O fator que mais pesa: a empresa já ter ganho naquela entidade.
- **Fuga de informação:** o n.º de concorrentes melhora muito o modelo de preço, mas só se
  sabe depois do concurso; não entra. O perfil das empresas no teste usa só concursos anteriores à data.

## Limites

- Os cadernos só se descarregam sem registo na plataforma **acingov** (~48% dos concursos de limpeza);
  a Vortal (~42%) exige conta.
- Um caderno digitalizado e um PDF sem mapa de caracteres ficaram de fora (precisariam de OCR).
- A chance por posição mede-se entre quem concorreu; não diz nada sobre o preço que a empresa vai propor.
- Nomes de pessoas singulares do BASE são anonimizados ("pessoa singular").

## Estrutura

```
fase0/   validação: setores no TED, qualidade do BASE, acesso aos cadernos, teste do Gemini
fase1/   recolha TED diária, atualização BASE semanal, base SQLite
fase2/   ligação TED ↔ BASE e lista diária de concursos abertos
fase3/   cadernos de encargos: texto, respostas certas, extração com Gemini e avaliação
fase4/   modelo de preço e comparação com regras simples
fase5/   teste com o passado e relatório por empresa
ted/     anúncios TED (um ficheiro por dia) e registo das execuções
base/    contratos de limpeza do BASE (um ficheiro por ano)
app.py   página web (Streamlit)
```

Cada fase tem um ficheiro `resultados*.md` com os números.

## Correr no computador

```bash
pip install -r requirements.txt scikit-learn
python fase1/carregar_base.py           # base/limpeza/*.csv -> db/base.sqlite
python fase1/recolher_ted.py            # anúncios novos -> ted/ e db/ted.sqlite
python fase5/relatorio_empresa.py <NIF> # relatório para uma empresa
streamlit run app.py                    # página web
```

Para ler cadernos com IA: chave gratuita do Google AI Studio em `.env` (`GEMINI_API_KEY=...`)
e `python fase5/relatorio_empresa.py <NIF> --requisitos`.

## Dados e atribuição

- **TED – Tenders Electronic Daily** (Serviço das Publicações da União Europeia), reutilização permitida com atribuição.
- **Portal BASE / IMPIC**, via dados.gov.pt.
- Recomendações de apoio à decisão: confirmar sempre nas peças do procedimento.
