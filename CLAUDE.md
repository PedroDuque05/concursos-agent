# Projeto: Agente de Concursos Públicos

## Como trabalhar comigo
- Objetivo do projeto: construir um sistema real de IA que funcione.
- Responder sempre em português de Portugal, com linguagem simples e didática.
- Explicar a partir de exemplos concretos, com contas passo a passo e os números do caso. Pouco texto, mais coisas expostas.
- Ser rigoroso: dizer o grau de confiança e o que não foi verificado. Não inventar dados nem campos de APIs; confirmar na documentação ou nos dados reais.

## Modo de trabalho (IMPORTANTE)
- **O Claude faz o trabalho todo:** escreve o código, corre-o, vê os resultados, corrige os erros e usa o git. Não me pede para escrever nem correr código.
- **Eu (Pedro) só faço o que exige uma pessoa:** criar contas e chaves de API, aceitar termos, decidir o setor, aprovar coisas importantes.
- **Não esperar:** critérios que dependem de tempo (ex.: 7 dias do Actions) medem-se em paralelo e não bloqueiam as fases seguintes. Avançar sempre.
- Quando precisares de mim, diz exatamente o que fazer, passo a passo, e porquê.
- Mostra sempre o resultado de cada passo (números, tabelas), com uma explicação curta.
- Uma coisa de cada vez. Cada passo tem de terminar com algo que corre e um resultado visível.
- Cada fase termina com um número medido (taxa de acerto, erro, contagem). Sem número, a fase não está acabada.

## A ideia
Um sistema que todos os dias lê os concursos públicos novos, descobre quais servem a uma empresa concreta (PME), prevê a que preço vão ser ganhos e diz "concorrer / não concorrer, porquê".

- **Utilizador:** PMEs que vendem ao Estado (limpeza, informática, consultoria…) e consultores de contratação pública.
- **Problema:** centenas de anúncios por semana, cadernos de encargos longos, decisão difícil sobre requisitos e preço.

## Fontes de dados (públicas e gratuitas)
- **TED (Tenders Electronic Daily):** anúncios de concursos da UE. API oficial gratuita, sem chave (TED Search API v3, documentação em docs.ted.europa.eu). Dados abertos, reutilização permitida com atribuição.
- **Portal BASE:** histórico de contratos públicos portugueses 2012–2026 (preço base, preço contratual, adjudicatário, CPV, tipo de procedimento). Extração gratuita em base.gov.pt e em dados.gov.pt (domínio público).
- **Plataformas de contratação** (acingov, Vortal, etc.): cadernos de encargos em PDF. O acesso pode exigir registo; verificar caso a caso.

## Arquitetura: 4 camadas
1. **Dados:** recolha diária do TED, filtro por regras (país, CPV, região, prazo, valor face à capacidade da empresa) e histórico do BASE. O filtro é feito sem LLM, para manter o custo a zero.
2. **LLM:** extração estruturada (JSON) do anúncio e do caderno de encargos, validações automáticas e comparação dos requisitos com o perfil da empresa.
3. **ML:** prever o rácio preço contratual ÷ preço base com o histórico do BASE. Começar SEMPRE pelo modelo de referência simples (mediana do rácio por CPV) e só aceitar modelos que o batam.
4. **Decisão + produto:** agente com ferramentas (procurar_anuncios, ler_documento, historico_base, prever_preco, perfil_empresa), relatório "concorrer / não concorrer" com grau de confiança, e-mail diário e feedback útil / não útil.

## Exemplo real de referência
Anúncio TED 300566-2026, Instituto Superior Técnico: limpeza do campus da Alameda (Lisboa), CPV 90910000, valor estimado 676.212,00 € sem IVA, 12 meses renovável até 36, prazo de entrega 01/06/2026, critério único: preço, caução de 5%, peças só em português na acingov.pt.

## Plano por fases
| Fase | Conteúdo | Output | Critério para avançar |
|---|---|---|---|
| 0 | Validação | Relatório de viabilidade + setor escolhido | Ver abaixo |
| 1 | Pipeline de dados (TED diário + histórico BASE) | Base de dados atualizada sozinha | 7 dias seguidos sem falhas (medido em paralelo) |
| 2 | Filtro por regras + ligação TED↔BASE | Lista diária de concursos de limpeza abertos, com perfil da entidade | % de anúncios TED de limpeza encontrados no BASE; filtro sem LLM |
| 3 | LLM nos cadernos | Requisitos extraídos (área, horas, pessoal, alvarás, certificações, visita, penalidades, capacidade financeira) | Precisão e recall em 30 cadernos acingov (verdade feita pelo Claude a ler os PDF) |
| 4 | ML de preço | Modelo + tabela de erros | Erro absoluto do rácio menor que a mediana por procedimento (0,891) em concursos 2025–2026 nunca vistos |
| 5 | Decisão (perfil da empresa por NIF + preço + requisitos) | Relatório "concorrer / não concorrer, porquê" | Teste com o passado: em que posição o vencedor real fica na lista do sistema (top-3 %) |
| 6 | Produto | E-mail diário (Actions) + interface Streamlit | Corre sozinho; relatórios gerados todos os dias |
| 7 | Portfólio | README, métricas | — |

Notas do plano (15/12/2026):
- O antigo "LLM nos anúncios" (50 anúncios) foi retirado: o TED já dá esses campos estruturados (Fase 0.4: 100%). O LLM só vale a pena onde o TED não chega: os cadernos.
- Na Fase 4, usar só variáveis conhecidas ANTES do concurso fechar (preço base, distrito, entidade, duração, critério, ano). O nº de concorrentes só se sabe depois: não usar como entrada.

### Fase 0: as 5 validações
- **0.1 Setor:** contar os anúncios portugueses por CPV no TED nos últimos 12 meses. Critério: ≥ 3 anúncios por semana e cadernos não demasiado técnicos (evitar a construção no início).
- **0.2 BASE:** no setor escolhido, % de contratos com preço base e preço contratual válidos (rácio entre 0,3 e 1,0). Critério: ≥ 1.000 contratos utilizáveis.
- **0.3 Cadernos:** tentar descarregar os PDFs de 20 anúncios. Critério: ≥ 50% acessíveis.
- **0.4 LLM:** extrair 10 anúncios com o Gemini grátis e conferir à mão. Critério: ≥ 70% corretos.
- **0.5 PMEs:** RETIRADO (15/12/2026). O projeto não depende de terceiros: as PMEs normalmente não partilham dados.

## Independência de terceiros (decisão de 15/12/2026)
- O sistema usa só dados públicos (TED, BASE, peças públicas). Não precisa de dados de nenhuma empresa.
- **Perfil da empresa:** construído a partir do histórico público dela no BASE (contratos ganhos, regiões, valores, entidades, CPV).
- **Avaliação:** teste com o passado (backtesting) em concursos já decididos, sem pedir opinião a utilizadores.

## Mapa de falhas (nenhuma mata o projeto)
- Poucos anúncios → juntar setores ou alargar a Espanha
- API TED falha → descarregamentos em massa ou BASE
- Preços BASE maus → anúncios de adjudicação do TED ou prever intervalos
- ML não bate a mediana → usar a mediana e documentar
- Cadernos inacessíveis → trabalhar só com o anúncio; o utilizador carrega o PDF
- LLM grátis fraco → outro modelo grátis ou Ollama local
- Teste com o passado fraco → começar pela mediana do rácio e por regras simples (região, valor), e documentar

## Regras técnicas
- **Custo zero:** só serviços gratuitos. Confirmar os limites dos tiers grátis antes de depender deles.
- **Segredos:** a chave Gemini fica em `.env`, que está SEMPRE no `.gitignore`. Nunca pôr chaves no código.
- **Privacidade:** o tier grátis do Gemini pode usar os dados para treino. Só enviar dados públicos; nunca dados privados de empresas.
- **Pesado no computador, leve na nuvem:** histórico BASE, limpeza e treino de ML correm no computador. A recolha diária, os relatórios e a interface correm em GitHub Actions / Streamlit.

## Stack
Python 3.12+, Git/GitHub, requests, pandas, pdfplumber, SQLite (depois Postgres/Supabase), Gemini API (tier grátis) ou Ollama, scikit-learn (depois LightGBM), FastAPI, Streamlit, GitHub Actions.

## Estrutura de pastas
```
concursos-agent/
├── CLAUDE.md
├── README.md
├── .env            (não vai para o GitHub)
├── .gitignore
├── fase0/
│   ├── contar_setores.py
│   └── resultados.md
└── dados/          (ficheiros grandes; não vão para o GitHub)
```

## Estado atual
- Repositório GitHub criado (vazio): https://github.com/PedroDuque05/concursos-agent
- Teste à API TED (14/12/2026): 8.945 concursos abertos (cn-standard) em PT nos últimos 12 meses; limpeza (909*) = 264, ≈ 5,1/semana.
- Fase 0, passo 0.1: FEITO em 14/12/2026. Script `fase0/contar_setores.py`, tabela em `fase0/resultados.md`. 8.990 anúncios em 12 meses; 19 divisões CPV com ≥ 3/semana; limpeza (909) = 269 (5,2/semana).
- A API TED devolve 429 (demasiados pedidos) ao fim de ~9 pedidos seguidos: o script espera e tenta de novo.
- SETOR ESCOLHIDO (14/12/2026): limpeza, CPV 909*.
- Fase 0, passo 0.2: FEITO em 14/12/2026. Script `fase0/base_limpeza.py`, tabelas em `fase0/resultados_base.md`, dados em `dados/base/limpeza.csv` (15 Excel anuais do dados.gov.pt, ~0,9 GB, em `dados/base/`). 24.025 contratos de limpeza; 20.398 utilizáveis (rácio 0,3–1,0); só 3.412 de concurso público/limitado (os ajustes diretos têm rácio 1,00 em 71% dos casos). Mediana do rácio nos concursos: 0,859.
- Ler os Excel do BASE: usar `engine="calamine"` (64 s por ano, contra 390 s do padrão). Filtrar o CPV por `cpvID=909`, não por `909`.
- Fase 0, passo 0.3: FEITO (no limite) em 14/12/2026. Script `fase0/cadernos_limpeza.py`, tabela em `fase0/resultados_cadernos.md`, ZIP em `dados/cadernos/`. 10/20 acessíveis sem registo (50%). Por plataforma (269 anúncios de limpeza): acingov 48% (10/10 acessíveis: o link do TED no campo `document-url-lot` dá um ZIP com CE + PP; tirar os "=" do fim do link), Vortal 42% (0/10: exige conta; NÃO usar a API interna da Vortal), anogov 7% (não testado).
- Pendente do Pedro: criar conta gratuita na Vortal (community.vortal.biz), se for gratuita, para testar o acesso aos documentos.
- Chave Gemini em `.env` (`GEMINI_API_KEY`), testada a 15/12/2026: funciona com `gemini-flash-latest` (cabeçalho `x-goog-api-key`). `gemini-2.5-flash` já não está disponível para contas novas. Limites do tier grátis ainda por confirmar.
- Fase 0, passo 0.4: FEITO em 15/12/2026. Script `fase0/extrair_gemini.py`, tabela em `fase0/resultados_gemini.md`, JSON em `dados/gemini/`. 10 anúncios (PDF do anúncio em PT → Gemini → JSON com 8 campos), comparados com os campos estruturados do TED: 78/78 corretos (100%). ≈ 7.400 tokens por anúncio. Atenção: o teste é fácil (o PDF do anúncio é gerado a partir dos mesmos dados do TED); o teste difícil são os cadernos de encargos (Fase 3).
- Campos TED úteis (confirmados): buyer-name, classification-cpv, estimated-value-proc, deadline-receipt-tender-date-lot, duration-period-value-lot/-unit-lot, award-criterion-type-lot (price/cost/quality), guarantee-required-lot, guarantee-required-description-lot, renewal-maximum-lot, document-url-lot.
- Fase 0 concluída (0.1–0.4; 0.5 retirado).
- Repositório: branch `main`, remoto `origin` = github.com/PedroDuque05/concursos-agent (push funciona a partir deste computador).
- Fase 1 (TED) em curso desde 15/12/2026: `fase1/recolher_ted.py` guarda os anúncios PT (cn-standard, todos os setores) em `ted/anuncios/AAAA-MM-DD.jsonl` (no git) e regista cada execução em `ted/execucoes.csv`; reconstrói `db/ted.sqlite` (fora do git; `--so-bd` só reconstrói). Carga inicial: 9.004 anúncios. GitHub Actions `.github/workflows/recolha_diaria.yml` corre às 06:00 UTC e faz commit de `ted/`. `fase1/verificar.py` mede os dias seguidos sem falhas (critério: 7).
- 15/12/2026: primeira execução do Actions OK (✅, 19 s, commit "Recolha TED 2026-12-15"). O Actions faz commits em `main`: fazer `git pull` antes de cada push.
- BASE, coluna `concorrentes` (concursos de limpeza): preenchida em 4.429 de 5.406 (82%; ≥ 93% em 2020–2023). Formato: uma linha por concorrente, "NIF-Nome". Mediana de 8 concorrentes por concurso. `adjudicatarios` tem `nifEntContrato`, `descEntContrato`, `NUTsCod` e `adjudicatarioPME=Sim/Não` (26% dos contratos de limpeza ganhos por PME; 7.919 empresas diferentes). Dá para o teste com o passado: sabemos quem concorreu, quem ganhou e por quanto.
- 15/12/2026: `fase1/carregar_base.py` cria `db/base.sqlite` (fora do git) a partir de `dados/base/limpeza.csv`: tabelas contratos (24.025), adjudicatarios, concorrentes (53.824), locais (distrito/concelho) e vista `empresas` (1.824 NIF; nome = o mais frequente). Nos concursos com lista, o vencedor está na lista em 99% (4.375/4.429); 2.735 desses têm também rácio utilizável → base do teste com o passado.
- Regras aprendidas: a chave da empresa é o NIF (o nome varia: "Euromex, Lda." vs "EUROMEX - FACILITY SERVICES, LDA."). Concorrentes sem NIF ("--Nome") são pessoas singulares, quase só em ajustes diretos: ficam só no computador e nunca vão para o Gemini.
- Nota: a vista `empresas` conta todos os procedimentos com lista (também consultas prévias e ajustes diretos); para o teste com o passado filtrar `competitivo = 1`.
- Fase 2: FEITA em 15/12/2026.
  - `fase2/ligar_ted_base.py`: liga anúncios TED de limpeza a procedimentos BASE (tabela `ligacoes` em db/base.sqlite). 143/180 (79%) dos anúncios com prazo há > 120 dias ligados: 89 pelo link das peças (o `linkPecasProc` do BASE é igual ao `document-url-lot` do TED), 54 por NIF da entidade + preço base a ±1%. Resultado em `fase2/resultados_ligacao.md`.
  - `fase2/lista_diaria.py`: concursos de limpeza abertos hoje (só regras, sem LLM) + histórico da entidade pelo NIF + preço provável (rácio da entidade se ≥ 3 concursos, senão mediana geral). Filtros `--valor-min`, `--valor-max`, `--cidades`. Saída `fase2/lista_hoje.md` (15 abertos a 15/12/2026).
  - TED agora guarda `buyer-identifier` (= NIF da entidade, coluna `entidade_nif`).
- CORREÇÃO IMPORTANTE (15/12/2026): o BASE repete o preço base do procedimento inteiro em cada lote. O rácio certo é por procedimento (soma dos lotes / preço base): tabela `procedimentos` em db/base.sqlite (21.314, dos quais 978 com vários lotes). Mediana nos concursos: 0,891 por procedimento (0,859 por contrato estava enviesado). Ex.: IST 2026, lotes 0,28 e 0,57 → 0,854 no procedimento.
- Nos anúncios TED ligados (concursos grandes), o erro médio da regra "mediana geral 0,891" é 0,124; com 0,859 era 0,115 → os concursos grandes podem ter descontos maiores (usar o valor como variável na Fase 4).
- Lacunas fechadas (15/12/2026):
  - BASE na nuvem: `fase1/atualizar_base.py` grava `base/limpeza/AAAA.csv` (no git, 19 MB; ordenado; pessoas singulares com nome "pessoa singular", o BASE já lhes esconde o NIF). `carregar_base.py` lê destes ficheiros. Workflow `atualizar_base.yml` ao domingo 07:00 UTC (ano atual + anterior).
  - Lista diária na nuvem: `recolha_diaria.yml` também corre `carregar_base.py` + `lista_diaria.py` e faz commit de `fase2/lista_hoje.md`.
  - Os dois workflows partilham `concurrency: escrita-repositorio` e fazem `git pull --rebase` antes do push.
  - Limites do Gemini grátis: a documentação oficial NÃO os publica para os modelos Flash; diz para ver em https://aistudio.google.com/rate-limit (precisa da sessão do Pedro). Confirma: no tier grátis os dados são usados pela Google → só dados públicos.
- O repositório GitHub é PÚBLICO: nunca pôr lá dados pessoais nem segredos.
- Fase 3 (15/12/2026), em curso:
  - `fase3/preparar_cadernos.py`: 30 anúncios acingov → ZIP → caderno de encargos (pelo nome; ZIP dentro de ZIP) → `dados/cadernos/<n>/caderno.txt`. 27 utilizáveis: 779292 digitalizado, 990-2026 PDF sem mapa de caracteres ("(cid:..)", precisa de OCR), 195602 = mesmo caderno que 122384.
  - Campos (5): visita_obrigatoria, certificacoes_iso, produtos_ecologicos, transmissao_pessoal (art. 285.º CT), encarregado_obrigatorio. Regras em `fase3/verdade.json` (_regras), usadas na anotação E no prompt. Campos numéricos (área, trabalhadores) adiados: estão em tabelas/anexos.
  - Verdade: anotada pelo Claude com `fase3/trechos.py` (trechos por palavras-chave), antes de ver o Gemini; depois cada desacordo foi conferido no texto completo (2 erros meus corrigidos).
  - `fase3/extrair_cadernos.py <modelo>`: `gemini-3.5-flash-lite` → 119/132 (90%); recall 100% em todos os campos, mas falsos "sim": transmissão de pessoal (precisão 45%, inventou cláusulas em 3 cadernos e confundiu o art. 419.º-A CCP), ISO (33%: conta as certificações da própria entidade), encarregado (80%). `gemini-3.5-flash` a correr.
  - Gemini 15/12/2026: `gemini-flash-latest` sem resposta (timeouts/503); `gemini-3.5-flash` ~1 min por caderno; `gemini-3.5-flash-lite` ~1–2 s. Um caderno ≈ 24.000 tokens.
- Fase 4 (15/12/2026): `fase4/modelo_preco.py`. 3.386 concursos (treino ≤ 2024: 2.540; teste 2025–2026: 846). MAE do rácio: mediana geral 0,1067; mediana por CPV 0,1018 (melhor regra); mediana da entidade 0,1068; gradient boosting 0,0974 (bate a melhor regra por 4,3%). Ganho pequeno: o rácio tem muito ruído que as variáveis de antes do concurso não explicam.
- Fase 5, 1.ª versão (15/12/2026): `fase5/teste_passado.py`. 703 concursos 2025–2026 com vencedor na lista; ~860 empresas ordenadas por concurso com perfil só do passado (região 3, entidade 1, tamanho 1, atividade 0,5, sucesso 1). Vencedor: posição mediana 12 (regra "mais vitórias": 18); top-3 18% (16%); top-10 46% (42%); top-50 82% (68%). Pesos escolhidos à mão; para os afinar usar 2024 como validação, nunca o teste.
- Relatório por empresa (15/12/2026): `python fase5/relatorio_empresa.py <NIF> [--requisitos]` → `fase5/relatorios/<NIF>.md` (fora do git). Perfil BASE + concursos TED abertos + posição entre ~860 empresas + preço provável com intervalo (percentis 20–80 da entidade, ou de concursos de tamanho parecido) + requisitos do caderno (acingov, `gemini-3.5-flash-lite`, cache em `dados/cadernos/<n>/requisitos_*.json`). Decisão: ✅ região + tamanho (percentis 10–90 da empresa) + top-10; 🤔 um dos dois + top-30; ❌ resto. Exemplo testado: TMLJ (517640112) → 5 ✅, 7 🤔, 3 ❌ em 15 abertos.
- Fase 6 (15/12/2026): `app.py` (Streamlit) + `requirements.txt`. Constrói db/base.sqlite e db/ted.sqlite a partir dos ficheiros do repositório (cache por data dos ficheiros). Separadores: relatório por empresa (805 empresas com ≥ 3 concursos), concursos abertos hoje (`fase2/lista_hoje.md`), como funciona (métricas). Testado com `streamlit.testing.v1.AppTest`. Requisitos por IA só aparecem se houver GEMINI_API_KEY (variável de ambiente ou segredo do Streamlit); recomendado NÃO pôr a chave na app pública.
- Velocidade: `procedimentos.distrito` pré-calculado em carregar_base → teste com o passado 3m43 → 39 s; relatório 3 min → 3 s.
- App publicada (15/12/2026): https://concursos-agent-ttaosnb5fu3fsuc6xbfy5t.streamlit.app/ (Streamlit Community Cloud, sem chave Gemini; atualiza-se a cada push no GitHub).
- App confirmada pelo Pedro a funcionar (15/12/2026). Fase 7: README.md escrito (público: quem visita o repositório).
- Cobertura nacional (15/12/2026): o TED só tem concursos acima dos limiares UE. `fase1/atualizar_anuncios_base.py` guarda os anúncios nacionais de limpeza (dados.gov.pt, conjunto "Anúncios" do BASE, semanal) em `base/anuncios/AAAA.jsonl` (2026: 490; 456 anúncios de procedimento, 250 = 55% NÃO estão no TED, preço base mediano 103 mil €). Atraso até ~9 dias; prazo mediano 15 dias → 69–96% ainda abertos quando chegam. `fase2/abertos.py` junta TED + nacionais sem repetidos (link das peças ou NIF + preço base). lista_diaria, relatorio_empresa e app usam-no. A 15/12/2026: 21 abertos (15 TED + 6 nacionais). No workflow semanal.
- Fase 5 afinada (15/12/2026): `fase5/afinar.py` escolhe os pesos SÓ com 2024 (subida por coordenadas, MRR) → `fase5/pesos.json`. 8 componentes (novas: regiao_recente, entidade_ganhou, tamanho_proximo). O que mais pesa: `entidade_ganhou` (2). Teste 2025–26 (medido uma vez): posição mediana 7 (antes 12), top-3 34% (antes 18%), top-10 59%, MRR 0,302; validação 2024 top-3 35% → sem sobreajuste. Chance de ganhar SE concorrer, por posição (2024 / 2025–26): 1.º 35%/30%; 2–3 16%/19%; 4–10 11%/12%; resto ~11%; média 13%/15%. Relatório: ✅ só no top-3 (+ região e tamanho), mostra a chance.
- E-mail diário (15/12/2026): `fase6/enviar_email.py` (Gmail SMTP com palavra-passe de aplicação). Configuração SÓ por segredos do GitHub: EMAIL_REMETENTE, EMAIL_PALAVRA_PASSE, EMAIL_DESTINO, EMPRESAS_NIF. Nunca escreve relatório/e-mails/NIF nos registos (públicos). Passo no fim de `recolha_diaria.yml`; sem EMPRESAS_NIF não faz nada. `--pre-visualizar f.html` para testar sem enviar.
- Fase 3, comparação (16/12/2026, `fase3/comparacao_modelos.md`): 24 cadernos comuns. flash-lite 105/117 (90%), flash 111/117 (95%); recall 100% nos dois; precisão transmissão 44% vs 57%, ISO 33% vs 60%, encarregado 78% vs 90%. flash ~1 min/caderno e quota grátis esgota em ~15–20 cadernos/dia.
- Requisitos com dois modelos (16/12/2026, `relatorio_empresa.requisitos`): flash-lite lê tudo; se disser "sim" a transmissão de pessoal ou ISO, o flash confirma (fica "sim" só se os dois concordarem; ISO = interseção). Medido nas respostas guardadas: 92% (lite 90%, flash 95%), flash chamado em 11/24 cadernos. Confirmação com 1 tentativa só: se o flash falhar (quota), segue com o lite marcado "não confirmado" e tenta de novo na próxima execução. Cache por modelo em `dados/cadernos/<n>/requisitos_<modelo>.json`.
- Próximo passo: e-mail diário (precisa de conta do Pedro); Fase 7 (README).
- Atualizar esta secção no fim de cada sessão de trabalho.
