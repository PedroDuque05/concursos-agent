"""Fase 1: carrega o histórico BASE de limpeza para db/base.sqlite.

Entrada: base/limpeza/AAAA.csv (fase1/atualizar_base.py; no git, com pessoas singulares anonimizadas).
Saída (fica só no computador, como o resto do BASE):
- contratos       : um contrato por linha, com preços e rácio já calculados
- adjudicatarios  : quem ganhou cada contrato (pode haver vários)
- concorrentes    : quem concorreu a cada contrato, e se ganhou
- locais          : distrito e concelho onde o contrato é executado
- empresas (vista): perfil público de cada empresa, pelo NIF
"""

import re
import sqlite3
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
PASTA_CSV = RAIZ / "base" / "limpeza"
BD = RAIZ / "db" / "base.sqlite"

COMPETITIVOS = {"Concurso público", "Concurso limitado por prévia qualificação"}

ESQUEMA = """
DROP VIEW IF EXISTS empresas;
DROP TABLE IF EXISTS contratos;
DROP TABLE IF EXISTS adjudicatarios;
DROP TABLE IF EXISTS concorrentes;
DROP TABLE IF EXISTS locais;
DROP TABLE IF EXISTS procedimentos;

CREATE TABLE contratos (
    idcontrato        INTEGER PRIMARY KEY,
    idprocedimento    INTEGER,
    n_anuncio         TEXT,
    procedimento      TEXT,
    competitivo       INTEGER,  -- 1 = concurso público ou limitado
    objeto            TEXT,
    entidade_nif      TEXT,
    entidade          TEXT,
    data_publicacao   TEXT,
    data_celebracao   TEXT,
    ano               INTEGER,
    cpv_principal     TEXT,     -- 8 dígitos
    cpvs              TEXT,     -- separados por vírgula
    preco_base        REAL,
    preco_contratual  REAL,
    preco_efetivo     REAL,
    racio             REAL,     -- preco_contratual / preco_base
    utilizavel        INTEGER,  -- 1 = rácio entre 0,3 e 1,0
    prazo_dias        INTEGER,
    n_concorrentes    INTEGER,  -- NULL = lista não preenchida
    link_pecas        TEXT,     -- igual ao document-url-lot do TED (chave da Fase 2)
    id_incm           TEXT      -- n.º do anúncio no Diário da República
);
-- Um procedimento (concurso) pode ter vários contratos (lotes). O BASE repete o
-- preço base do procedimento inteiro em cada lote, por isso o rácio certo é por
-- procedimento: soma dos preços contratuais / preço base.
CREATE TABLE procedimentos (
    idprocedimento    INTEGER PRIMARY KEY,
    entidade_nif      TEXT,
    entidade          TEXT,
    procedimento      TEXT,
    competitivo       INTEGER,
    data_publicacao   TEXT,
    ano               INTEGER,
    cpv_principal     TEXT,
    n_contratos       INTEGER,
    preco_base        REAL,
    preco_contratual  REAL,     -- soma dos lotes
    racio             REAL,
    utilizavel        INTEGER,
    link_pecas        TEXT,
    id_incm           TEXT,
    distrito          TEXT      -- o mais frequente nos locais dos seus contratos
);
CREATE INDEX idx_contr_proc ON contratos(idprocedimento);
CREATE INDEX idx_proc_link ON procedimentos(link_pecas);
CREATE INDEX idx_proc_nif ON procedimentos(entidade_nif);
CREATE TABLE adjudicatarios (
    idcontrato INTEGER, nif TEXT, nome TEXT, nuts TEXT, pme INTEGER
);
CREATE TABLE concorrentes (
    idcontrato INTEGER, nif TEXT, nome TEXT, ganhou INTEGER
);
CREATE TABLE locais (
    idcontrato INTEGER, distrito TEXT, concelho TEXT
);
CREATE INDEX idx_adj_nif ON adjudicatarios(nif);
CREATE INDEX idx_adj_contrato ON adjudicatarios(idcontrato);
CREATE INDEX idx_conc_nif ON concorrentes(nif);
CREATE INDEX idx_conc_contrato ON concorrentes(idcontrato);
CREATE INDEX idx_locais_contrato ON locais(idcontrato);

CREATE VIEW empresas AS
SELECT
    c.nif,
    -- O nome muda de anúncio para anúncio; o NIF não. Usa o nome mais frequente
    -- entre os adjudicatários (mais fiável) ou, se nunca ganhou, entre os concorrentes.
    COALESCE(
        (SELECT a.nome FROM adjudicatarios a WHERE a.nif = c.nif
         GROUP BY a.nome ORDER BY COUNT(*) DESC LIMIT 1),
        (SELECT c2.nome FROM concorrentes c2 WHERE c2.nif = c.nif
         GROUP BY c2.nome ORDER BY COUNT(*) DESC LIMIT 1)
    )                                                 AS nome,
    COUNT(*)                                          AS concursos_concorridos,
    SUM(c.ganhou)                                     AS concursos_ganhos,
    ROUND(1.0 * SUM(c.ganhou) / COUNT(*), 3)          AS taxa_vitoria,
    ROUND(SUM(CASE WHEN c.ganhou = 1 THEN k.preco_contratual END)) AS valor_ganho,
    MIN(k.ano)                                        AS primeiro_ano,
    MAX(k.ano)                                        AS ultimo_ano
FROM concorrentes c JOIN contratos k USING (idcontrato)
WHERE c.nif IS NOT NULL
GROUP BY c.nif;
"""


def entradas(texto):
    """'a=1|b=2\\na=3|b=4' -> [{'a':'1','b':'2'}, {'a':'3','b':'4'}]"""
    if not isinstance(texto, str):
        return []
    lista = []
    for linha in texto.splitlines():
        campos = dict(p.split("=", 1) for p in linha.split("|") if "=" in p)
        if campos:
            lista.append(campos)
    return lista


def nif_limpo(nif):
    return re.sub(r"\D", "", str(nif or "")) or None


def concorrentes_de(texto):
    """'502117281-Iberlim\\n504458086-Sá Limpa' -> [('502117281','Iberlim'), ...]"""
    if not isinstance(texto, str):
        return None
    lista = []
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        m = re.match(r"^\s*([A-Za-z]{0,2}\d[\d\s]*)\s*-\s*(.*)$", linha)
        lista.append((nif_limpo(m.group(1)), m.group(2).strip()) if m else (None, linha))
    return lista or None


def normalizar_link(link):
    """Mesma regra nos dois lados (TED e BASE): sem espaços, sem '=' no fim, minúsculas no domínio."""
    if not isinstance(link, str) or not link.strip():
        return None
    link = link.strip().rstrip("=").rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", link, flags=re.I)


def procedimentos(contratos):
    """Junta os contratos (lotes) de cada procedimento e calcula o rácio certo."""
    grupos = {}
    for c in contratos:
        grupos.setdefault(c[1], []).append(c)
    linhas = []
    for idproc, lotes in grupos.items():
        bases = [l[13] for l in lotes if l[13]]
        contratuais = [l[14] for l in lotes if l[14]]
        if not bases or not contratuais:
            base, soma, racio = (bases[0] if bases else None), sum(contratuais) or None, None
        else:
            # Se todos os lotes têm o mesmo preço base, é o do procedimento inteiro: conta uma vez.
            base = bases[0] if len(set(bases)) == 1 else sum(bases)
            soma = sum(contratuais)
            racio = soma / base if base > 0 else None
        p = lotes[0]
        linhas.append((
            idproc, p[6], p[7], p[3], p[4], min(l[8] for l in lotes), p[10], p[11], len(lotes),
            base, soma, racio, int(racio is not None and 0.3 <= racio <= 1.0),
            next((l[20] for l in lotes if l[20]), None), next((l[21] for l in lotes if l[21]), None),
        ))
    return linhas


def main():
    df = pd.concat((pd.read_csv(f, low_memory=False) for f in sorted(PASTA_CSV.glob("*.csv"))), ignore_index=True)
    contratos, adjudicatarios, concorrentes, locais = [], [], [], []
    sem_nif = 0
    for r in df.itertuples(index=False):
        ent = entradas(r.adjudicante)
        cpvs = [c.get("cpvID", "")[:8] for c in entradas(r.CPV) if c.get("cpvID")]
        principal = next((c.get("cpvID", "")[:8] for c in entradas(r.CPV)
                          if c.get("CPVObjeto") == "Principal"), cpvs[0] if cpvs else None)
        base, contratual = r.precoBaseProcedimento, r.precoContratual
        racio = contratual / base if pd.notna(base) and base > 0 and pd.notna(contratual) else None

        vencedores = set()
        for a in entradas(r.adjudicatarios):
            nif = nif_limpo(a.get("nifEntContrato"))
            vencedores.add(nif)
            adjudicatarios.append((r.idcontrato, nif, a.get("descEntContrato", "").strip(),
                                   a.get("NUTsCod"), {"Sim": 1, "Não": 0}.get(a.get("adjudicatarioPME"))))

        lista = concorrentes_de(r.concorrentes)
        if lista:
            for nif, nome in dict.fromkeys(lista):  # sem repetidos
                sem_nif += nif is None
                concorrentes.append((r.idcontrato, nif, nome, int(nif in vencedores and nif is not None)))

        for linha in (r.LocalExecucao.splitlines() if isinstance(r.LocalExecucao, str) else []):
            partes = [p.strip() for p in linha.split(",")]
            if len(partes) >= 2:
                locais.append((r.idcontrato, partes[1], partes[2] if len(partes) > 2 else None))

        contratos.append((
            r.idcontrato, r.idprocedimento, r.nAnuncio if isinstance(r.nAnuncio, str) else None,
            r.tipoprocedimento, int(r.tipoprocedimento in COMPETITIVOS),
            r.objectoContrato, nif_limpo(ent[0].get("nifEntContrato")) if ent else None,
            ent[0].get("descEntContrato", "").strip() if ent else None,
            str(r.dataPublicacao)[:10], str(r.dataCelebracaoContrato)[:10] if pd.notna(r.dataCelebracaoContrato) else None,
            int(r.Ano), principal, ",".join(dict.fromkeys(cpvs)),
            base if pd.notna(base) else None, contratual if pd.notna(contratual) else None,
            r.PrecoTotalEfetivo if pd.notna(r.PrecoTotalEfetivo) else None,
            racio, int(racio is not None and 0.3 <= racio <= 1.0 and contratual > 0),
            int(r.prazoExecucao) if pd.notna(r.prazoExecucao) else None,
            len(set(lista)) if lista else None,
            normalizar_link(getattr(r, "linkPecasProc", None)),
            str(int(r.idINCM)) if pd.notna(getattr(r, "idINCM", None)) else None,
        ))

    BD.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(BD)
    con.executescript(ESQUEMA)
    con.executemany(f"INSERT INTO contratos VALUES ({','.join('?' * 22)})", contratos)
    con.executemany("INSERT INTO adjudicatarios VALUES (?,?,?,?,?)", adjudicatarios)
    con.executemany("INSERT INTO concorrentes VALUES (?,?,?,?)", concorrentes)
    con.executemany("INSERT INTO locais VALUES (?,?,?)", locais)
    con.executemany(
        "INSERT INTO procedimentos (idprocedimento, entidade_nif, entidade, procedimento, competitivo, "
        "data_publicacao, ano, cpv_principal, n_contratos, preco_base, preco_contratual, racio, "
        f"utilizavel, link_pecas, id_incm) VALUES ({','.join('?' * 15)})", procedimentos(contratos))
    con.execute("""
        UPDATE procedimentos SET distrito = (
            SELECT l.distrito FROM locais l JOIN contratos c USING (idcontrato)
            WHERE c.idprocedimento = procedimentos.idprocedimento AND l.distrito IS NOT NULL
            GROUP BY l.distrito ORDER BY COUNT(*) DESC LIMIT 1)""")
    con.commit()

    q = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    print(f"Base: {BD}")
    print(f"  contratos       {q('SELECT COUNT(*) FROM contratos'):>7}")
    print(f"  adjudicatarios  {q('SELECT COUNT(*) FROM adjudicatarios'):>7}")
    print(f"  concorrentes    {q('SELECT COUNT(*) FROM concorrentes'):>7}  (sem NIF: {sem_nif})")
    print(f"  locais          {q('SELECT COUNT(*) FROM locais'):>7}")
    print(f"  empresas        {q('SELECT COUNT(*) FROM empresas'):>7}")
    print(f"  procedimentos   {q('SELECT COUNT(*) FROM procedimentos'):>7}  "
          f"(com vários lotes: {q('SELECT COUNT(*) FROM procedimentos WHERE n_contratos > 1')})")
    for titulo, tabela in (("por contrato     ", "contratos"), ("por procedimento ", "procedimentos")):
        n, med = con.execute(
            f"SELECT COUNT(*), (SELECT racio FROM {tabela} WHERE competitivo=1 AND utilizavel=1 "
            f"ORDER BY racio LIMIT 1 OFFSET (SELECT COUNT(*)/2 FROM {tabela} WHERE competitivo=1 AND utilizavel=1)) "
            f"FROM {tabela} WHERE competitivo=1 AND utilizavel=1").fetchone()
        print(f"  concursos utilizáveis {titulo}: {n:>5}, mediana do rácio {med:.3f}")
    # Verificação: em cada concurso com lista, o vencedor devia estar entre os concorrentes.
    com_lista = q("SELECT COUNT(DISTINCT idcontrato) FROM concorrentes")
    com_venc = q("SELECT COUNT(DISTINCT idcontrato) FROM concorrentes WHERE ganhou = 1")
    print(f"  contratos com lista de concorrentes: {com_lista}; "
          f"com o vencedor encontrado na lista: {com_venc} ({com_venc / com_lista:.0%})")
    con.close()


if __name__ == "__main__":
    main()
