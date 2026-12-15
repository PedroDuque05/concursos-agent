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
import sys
import json
import sqlite3
import statistics
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).parent))
from abertos import concursos_abertos  # noqa: E402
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
    p.add_argument("--distritos", nargs="*", help="ex.: Lisboa Porto (distrito da entidade, pelo BASE)")
    args = p.parse_args()
    hoje = date.today().isoformat()

    abertos = concursos_abertos(hoje)

    base = sqlite3.connect(BD_BASE)
    geral = sorted(r[0] for r in base.execute(
        "SELECT racio FROM procedimentos WHERE competitivo = 1 AND utilizavel = 1"))
    mediana_geral = geral[len(geral) // 2]
    distrito_de = {}
    for nif_e, d in base.execute("""
            SELECT entidade_nif, distrito FROM procedimentos WHERE distrito IS NOT NULL
            GROUP BY entidade_nif, distrito ORDER BY entidade_nif, COUNT(*) DESC"""):
        distrito_de.setdefault(nif_e, d)

    linhas, detalhes, mostrados = [], [], 0
    for c in abertos:
        num, ent, nif, titulo, valor = c["num"], c["entidade"], c["entidade_nif"], c["titulo"], c["valor"]
        prazo, crit, link = c["prazo"], c["criterio"], c["link"]
        distrito = distrito_de.get(nif)
        if not (args.valor_min <= (valor or 0) <= args.valor_max):
            continue
        if args.distritos and (distrito or "").lower() not in {d.lower() for d in args.distritos}:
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
            f"| {prazo} | {c['fonte']} | {(ent or '')[:40]} | {distrito or '—'} | {euros(valor)} | "
            f"{euros(preco)} | {racio:.3f} ({fonte}) | {ultimo[:55] or '—'} |")
        detalhes.append(f"- **{c['fonte']} {num}** · {(titulo or '')[:140]} · critério: {crit or '—'} · "
                        f"peças: {link or '—'}")
    base.close()

    texto = "\n".join([
        f"# Concursos de limpeza abertos a {date.today():%d/%m/%Y}",
        "",
        f"- Abertos (CPV 909*): {len(abertos)} — TED (diário, acima dos limiares UE): "
        f"{sum(c['fonte'] == 'TED' for c in abertos)}; DR/BASE (semanal, nacionais): "
        f"{sum(c['fonte'] == 'DR' for c in abertos)}; depois dos filtros: **{mostrados}**",
        f"- Preço provável = valor estimado × rácio (da entidade, se tiver ≥ {MIN_HISTORICO} "
        f"concursos no BASE; senão a mediana geral {mediana_geral:.3f}). "
        "Regra simples: a Fase 4 tem de a bater.",
        "",
        "| Prazo | Fonte | Entidade | Distrito | Valor estimado | Preço provável | Rácio usado | Último concurso de limpeza (vencedor, rácio) |",
        "|---|---|---|---|---:|---:|---|---|",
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
