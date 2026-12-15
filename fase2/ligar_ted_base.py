"""Fase 2: ligar cada anúncio de limpeza do TED ao procedimento do BASE (o desfecho).

Entradas: db/ted.sqlite (Fase 1, recolher_ted.py) e db/base.sqlite (Fase 1, carregar_base.py).
Saída: tabela `ligacoes` em db/base.sqlite e fase2/resultados_ligacao.md.

Regras (por esta ordem):
  1. link   : o link das peças do TED é igual ao link do BASE (ligação exata);
  2. nif+preço: mesmo NIF da entidade e preço base a menos de 1% do valor estimado,
     com o contrato publicado no BASE depois do anúncio no TED.

Métrica: % de anúncios de limpeza ligados, só entre os que já tiveram tempo para
ter contrato (prazo de propostas há mais de 120 dias).
"""

import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BD_TED = RAIZ / "db" / "ted.sqlite"
BD_BASE = RAIZ / "db" / "base.sqlite"
RESULTADOS = Path(__file__).parent / "resultados_ligacao.md"
DIAS_PARA_CONTRATO = 120


def normalizar_link(link):
    """A mesma regra que fase1/carregar_base.py usa no lado do BASE."""
    if not isinstance(link, str) or not link.strip():
        return None
    link = link.strip().rstrip("=").rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", link, flags=re.I)


def plataforma(link):
    return (link or "(sem link)").split("/")[0]


def main():
    ted = sqlite3.connect(BD_TED)
    anuncios = ted.execute("""
        SELECT publication_number, publication_date, entidade, entidade_nif,
               valor_estimado, prazo_propostas, link_pecas
        FROM anuncios WHERE cpvs LIKE '%"909%'""").fetchall()
    ted.close()

    con = sqlite3.connect(BD_BASE)
    por_link = {}
    for idp, link in con.execute("SELECT idprocedimento, link_pecas FROM procedimentos WHERE link_pecas IS NOT NULL"):
        por_link.setdefault(link, []).append(idp)
    por_nif = {}
    for idp, nif, base, data in con.execute(
            "SELECT idprocedimento, entidade_nif, preco_base, data_publicacao FROM procedimentos "
            "WHERE competitivo = 1 AND preco_base > 0"):
        por_nif.setdefault(nif, []).append((idp, base, data))

    ligacoes = []
    for num, pub, ent, nif, valor, prazo, link in anuncios:
        link_n = normalizar_link(link)
        idp, metodo = None, None
        if link_n and link_n in por_link:
            idp, metodo = por_link[link_n][0], "link"
        elif nif and valor and nif in por_nif:
            candidatos = [(abs(b - valor) / valor, i) for i, b, d in por_nif[nif]
                          if abs(b - valor) <= 0.01 * valor and d >= pub]
            if candidatos:
                idp, metodo = min(candidatos)[1], "nif+preço"
        ligacoes.append((num, pub, prazo, plataforma(link_n), idp, metodo))

    con.execute("DROP TABLE IF EXISTS ligacoes")
    con.execute("""CREATE TABLE ligacoes (publication_number TEXT PRIMARY KEY, publication_date TEXT,
                   prazo_propostas TEXT, plataforma TEXT, idprocedimento INTEGER, metodo TEXT)""")
    con.executemany("INSERT INTO ligacoes VALUES (?,?,?,?,?,?)", ligacoes)
    con.commit()

    limite = (date.today() - timedelta(days=DIAS_PARA_CONTRATO)).isoformat()
    maduros = [l for l in ligacoes if l[2] and l[2] <= limite]
    ligados = [l for l in maduros if l[4]]
    n_link = sum(l[5] == "link" for l in ligados)

    plats = {}
    for l in maduros:
        p = plats.setdefault(l[3], [0, 0])
        p[0] += 1
        p[1] += bool(l[4])

    # Exemplo: o anúncio do IST.
    ex = con.execute("""
        SELECT l.publication_number, p.entidade, p.preco_base, p.preco_contratual, p.racio,
               p.n_contratos, l.metodo
        FROM ligacoes l JOIN procedimentos p USING (idprocedimento)
        WHERE l.publication_number = '300566-2026'""").fetchone()

    # Desfecho dos ligados: rácio e erro da regra simples (mediana 0,859).
    todos = sorted(r[0] for r in con.execute(
        "SELECT racio FROM procedimentos WHERE competitivo = 1 AND utilizavel = 1"))
    mediana = todos[len(todos) // 2]
    racios = [r[0] for r in con.execute(f"""
        SELECT p.racio FROM ligacoes l JOIN procedimentos p USING (idprocedimento)
        WHERE p.utilizavel = 1 AND l.prazo_propostas <= '{limite}'""")]
    erro_mediana = sum(abs(r - mediana) for r in racios) / len(racios) if racios else None
    con.close()

    linhas = [
        "# Fase 2: ligação TED ↔ BASE (limpeza)",
        "",
        f"- Data: {date.today():%d/%m/%Y}",
        f"- Anúncios de limpeza no TED (12 meses): {len(ligacoes)}",
        f"- Com prazo de propostas há mais de {DIAS_PARA_CONTRATO} dias (já deviam ter contrato): **{len(maduros)}**",
        f"- **Ligados ao BASE: {len(ligados)} / {len(maduros)} ({len(ligados) / len(maduros):.0%})**",
        f"  - pelo link das peças: {n_link}",
        f"  - pelo NIF + preço base: {len(ligados) - n_link}",
        f"- Ligados com rácio utilizável: {len(racios)}; erro médio da regra simples "
        f"(mediana por procedimento = {mediana:.3f}): "
        + (f"{erro_mediana:.3f}" if erro_mediana is not None else "—"),
        "",
        "## Por plataforma (anúncios com prazo há > 120 dias)",
        "",
        "| Plataforma | Anúncios | Ligados | % |",
        "|---|---:|---:|---:|",
        *[f"| {p} | {a} | {b} | {b / a:.0%} |" for p, (a, b) in sorted(plats.items(), key=lambda x: -x[1][0])],
        "",
    ]
    if ex:
        linhas += [
            "## Exemplo: IST, anúncio 300566-2026",
            "",
            f"- Ligado por: {ex[6]} → {ex[1]}, {ex[5]} contrato(s)",
            f"- Preço base {ex[2]:,.2f} € → contratado {ex[3]:,.2f} € (rácio {ex[4]:.3f})",
            "",
        ]
    texto = "\n".join(linhas)
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
