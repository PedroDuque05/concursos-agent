"""Fase 2: lista dos concursos de limpeza abertos hoje, com o histórico da entidade.

Filtro só por regras (sem LLM, custo zero):
  - CPV de limpeza (909*), prazo de propostas >= hoje
  - opcional: valor mínimo / máximo e cidades (perfil de uma empresa, Fase 5)

Para cada concurso junta, pelo NIF da entidade, o que o BASE sabe dela:
  - quantos concursos de limpeza já fez, quem ganhou o último e por quanto
  - mediana do rácio dessa entidade; preço provável = valor estimado x rácio
    (rácio da entidade se tiver >= 3 concursos, senão a mediana geral)

Saída: fase2/lista_hoje.md
"""

import argparse
import json
import sqlite3
import statistics
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BD_TED = RAIZ / "db" / "ted.sqlite"
BD_BASE = RAIZ / "db" / "base.sqlite"
SAIDA = Path(__file__).parent / "lista_hoje.md"
MIN_HISTORICO = 3


def euros(v):
    return "—" if v is None else f"{v:,.0f} €".replace(",", ".")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--valor-min", type=float, default=0)
    p.add_argument("--valor-max", type=float, default=1e12)
    p.add_argument("--cidades", nargs="*", help="ex.: Lisboa Porto (cidade da entidade)")
    args = p.parse_args()
    hoje = date.today().isoformat()

    ted = sqlite3.connect(BD_TED)
    abertos = ted.execute("""
        SELECT publication_number, entidade, entidade_nif, titulo, valor_estimado,
               prazo_propostas, criterio, duracao, link_pecas, dados
        FROM anuncios
        WHERE cpvs LIKE '%"909%' AND prazo_propostas >= ?
        ORDER BY prazo_propostas""", (hoje,)).fetchall()
    ted.close()

    base = sqlite3.connect(BD_BASE)
    geral = sorted(r[0] for r in base.execute(
        "SELECT racio FROM procedimentos WHERE competitivo = 1 AND utilizavel = 1"))
    mediana_geral = geral[len(geral) // 2]

    linhas, detalhes, mostrados = [], [], 0
    for num, ent, nif, titulo, valor, prazo, crit, dur, link, dados in abertos:
        cidade = (json.loads(dados).get("buyer-city") or {}).get("mul", [None])[0]
        if not (args.valor_min <= (valor or 0) <= args.valor_max):
            continue
        if args.cidades and (cidade or "").lower() not in {c.lower() for c in args.cidades}:
            continue
        mostrados += 1
        hist = base.execute("""
            SELECT idprocedimento, data_publicacao, preco_base, preco_contratual, racio
            FROM procedimentos
            WHERE entidade_nif = ? AND competitivo = 1 AND utilizavel = 1
            ORDER BY data_publicacao""", (nif,)).fetchall()
        racios = [h[4] for h in hist]
        if len(racios) >= MIN_HISTORICO:
            racio, fonte = statistics.median(racios), f"entidade ({len(racios)} concursos)"
        else:
            racio, fonte = mediana_geral, "geral"
        preco = valor * racio if valor else None

        ultimo = ""
        if hist:
            u = hist[-1]
            venc = base.execute("""
                SELECT a.nome FROM adjudicatarios a JOIN contratos c USING (idcontrato)
                WHERE c.idprocedimento = ? LIMIT 1""", (u[0],)).fetchone()
            ultimo = f"{u[1][:4]}: {venc[0] if venc else '?'} ({u[4]:.2f})"
        linhas.append(
            f"| {prazo} | {(ent or '')[:40]} | {cidade or '—'} | {euros(valor)} | "
            f"{euros(preco)} | {racio:.3f} ({fonte}) | {ultimo[:55] or '—'} |")
        detalhes.append(f"- **{num}** · {(titulo or '')[:140]} · critério: {crit or '—'} · "
                        f"duração: {dur or '—'} · peças: {link or '—'}")
    base.close()

    texto = "\n".join([
        f"# Concursos de limpeza abertos a {date.today():%d/%m/%Y}",
        "",
        f"- Abertos no TED (CPV 909*): {len(abertos)}; depois dos filtros: **{mostrados}**",
        f"- Preço provável = valor estimado × rácio (da entidade, se tiver ≥ {MIN_HISTORICO} "
        f"concursos no BASE; senão a mediana geral {mediana_geral:.3f}). "
        "Regra simples: a Fase 4 tem de a bater.",
        "",
        "| Prazo | Entidade | Cidade | Valor estimado | Preço provável | Rácio usado | Último concurso de limpeza (vencedor, rácio) |",
        "|---|---|---|---:|---:|---|---|",
        *linhas,
        "",
        "## Detalhe",
        "",
        *detalhes,
        "",
    ])
    SAIDA.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
