"""Fase 6: página web do Agente de Concursos (limpeza).

Correr no computador:   streamlit run app.py
Na nuvem:               Streamlit Community Cloud, a partir do repositório GitHub (ficheiro app.py).

As bases de dados são construídas a partir dos ficheiros do repositório:
  - db/base.sqlite  <- base/limpeza/AAAA.csv   (fase1/carregar_base.py)
  - db/ted.sqlite   <- ted/anuncios/*.jsonl    (fase1/recolher_ted.py --so-bd)
"""

import os
import sqlite3
import sys
from pathlib import Path

import streamlit as st

RAIZ = Path(__file__).resolve().parent
for pasta in ("fase1", "fase3", "fase5"):
    sys.path.insert(0, str(RAIZ / pasta))

st.set_page_config(page_title="Agente de Concursos · Limpeza", page_icon="🧹", layout="wide")


def versao_dados():
    """Muda quando os dados do repositório mudam (para refazer as bases)."""
    ficheiros = (list((RAIZ / "ted" / "anuncios").glob("*.jsonl")) + list((RAIZ / "base" / "limpeza").glob("*.csv"))
                 + list((RAIZ / "base" / "anuncios").glob("*.jsonl")))
    return max(f.stat().st_mtime for f in ficheiros), len(ficheiros)


@st.cache_resource(show_spinner="A preparar as bases de dados (só na primeira vez)...")
def preparar(_versao):
    import carregar_base
    import recolher_ted
    carregar_base.main()
    recolher_ted.construir_bd()
    import relatorio_empresa
    return relatorio_empresa.construir_perfis()


@st.cache_data
def empresas():
    con = sqlite3.connect(RAIZ / "db" / "base.sqlite")
    linhas = con.execute("""
        SELECT nif, nome, concursos_concorridos, concursos_ganhos FROM empresas
        WHERE concursos_concorridos >= 3 ORDER BY concursos_ganhos DESC""").fetchall()
    con.close()
    return linhas


def tem_chave_gemini():
    try:
        if "GEMINI_API_KEY" in st.secrets:
            os.environ["GEMINI_API_KEY"] = st.secrets["GEMINI_API_KEY"]
    except Exception:  # noqa: BLE001  (sem ficheiro de segredos)
        pass
    return bool(os.environ.get("GEMINI_API_KEY")) or (RAIZ / ".env").exists()


perfis = preparar(versao_dados())
import relatorio_empresa  # noqa: E402

st.title("🧹 Agente de Concursos Públicos · Limpeza")
st.caption("Dados públicos: TED (anúncios) e Portal BASE (contratos). "
           "Recomendações de apoio à decisão; confirmar sempre nas peças do procedimento.")

aba_empresa, aba_abertos, aba_sobre = st.tabs(["Relatório por empresa", "Concursos abertos hoje", "Como funciona"])

with aba_empresa:
    lista = empresas()
    rotulos = {f"{nome} · NIF {nif}": nif for nif, nome, conc, ganhos in lista}
    escolha = st.selectbox("Empresa (escreve parte do nome ou do NIF)", list(rotulos), index=None,
                           placeholder="ex.: Euromex, TMLJ, 517640112")
    com_req = False
    if tem_chave_gemini():
        com_req = st.checkbox("Ler os cadernos de encargos com IA (só acingov; mais lento)")
    if escolha:
        nif = rotulos[escolha]
        with st.spinner("A gerar o relatório..."):
            try:
                st.markdown(relatorio_empresa.gerar(nif, com_req, perfis=perfis, gravar=False))
            except ValueError as e:
                st.warning(str(e))

with aba_abertos:
    ficheiro = RAIZ / "fase2" / "lista_hoje.md"
    if ficheiro.exists():
        st.markdown(ficheiro.read_text(encoding="utf-8"))
    else:
        st.info("A lista diária ainda não foi gerada.")

with aba_sobre:
    st.markdown("""
**O que faz:** lê os concursos de limpeza novos no TED (todos os dias, concursos grandes) e no
Diário da República via BASE (todas as semanas, concursos nacionais), junta o histórico público
de cada entidade e de cada empresa no Portal BASE e diz a uma empresa onde vale a pena concorrer
e a que preço se costuma ganhar.

**Números medidos** (detalhes no repositório):

| Parte | Resultado |
|---|---|
| Ligação TED ↔ BASE | 79% dos anúncios ligados ao contrato |
| Preço (rácio contratado/base) | erro médio 0,097 (regra simples: 0,102), em 846 concursos de 2025–2026 |
| Recomendação | vencedor real na posição mediana 12 entre ~860 empresas (regra simples: 18) |
| Requisitos dos cadernos (IA) | 90% de campos certos em 27 cadernos; alguns falsos "sim" |

**Limites:** os requisitos só se leem nos cadernos da acingov; a decisão usa regras simples
(região, tamanho, posição) ainda não afinadas; nomes de pessoas singulares estão anonimizados.
""")
