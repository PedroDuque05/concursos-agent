"""Fase 5: relatório "concorrer / não concorrer" para uma empresa de limpeza (pelo NIF).

Junta:
  - perfil público da empresa no BASE (onde concorre, que tamanhos, com que sucesso, a que preço ganha);
  - concursos de limpeza abertos hoje no TED (db/ted.sqlite);
  - adequação: região, tamanho, entidade conhecida e posição entre todas as empresas (Fase 5);
  - preço provável e intervalo (percentis 20–80 de concursos parecidos);
  - requisitos do caderno de encargos (só acingov; Gemini, opção --requisitos).

Uso:
    python fase5/relatorio_empresa.py 502629428
    python fase5/relatorio_empresa.py 502629428 --requisitos
Saída: fase5/relatorios/<NIF>.md
"""

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "fase5"))
sys.path.insert(0, str(RAIZ / "fase3"))
sys.path.insert(0, str(RAIZ / "fase2"))
from abertos import concursos_abertos  # noqa: E402
from teste_passado import Perfil, carregar  # noqa: E402

BD_BASE = RAIZ / "db" / "base.sqlite"
_calib = json.loads((RAIZ / "fase5" / "pesos.json").read_text(encoding="utf-8"))
CHANCES = _calib.get("chance_se_concorrer_2024", [])
CHANCE_MEDIA = _calib.get("chance_media_concorrente_2024", 0.13)
BD_TED = RAIZ / "db" / "ted.sqlite"
PASTA = Path(__file__).parent / "relatorios"
MODELO_REQ = "gemini-3.5-flash-lite"      # lê tudo (rápido)
MODELO_CONFIRMA = "gemini-3.5-flash"       # confirma os "sim" de transmissão e ISO
TOP_CONCORRER = 3    # top-3: quem concorre ganha 16–35% (média 13%), medido em 2024 e confirmado em 2025–26
TOP_AVALIAR = 30


def euros(v):
    return "—" if v is None else f"{v:,.0f} €".replace(",", ".")


def distrito_das_entidades(con):
    """NIF da entidade -> distrito onde mais contrata limpeza (do BASE)."""
    mapa = {}
    for nif, distrito in con.execute("""
            SELECT c.entidade_nif, l.distrito FROM contratos c JOIN locais l USING (idcontrato)
            GROUP BY c.entidade_nif, l.distrito ORDER BY c.entidade_nif, COUNT(*) DESC"""):
        mapa.setdefault(nif, distrito)
    return mapa


def intervalo_preco(con, entidade_nif, valor):
    """Percentis 20/50/80 do rácio: da entidade (>= 3 concursos) ou de concursos de tamanho parecido."""
    r = [x[0] for x in con.execute(
        "SELECT racio FROM procedimentos WHERE competitivo=1 AND utilizavel=1 AND entidade_nif=?",
        (entidade_nif,))]
    fonte = f"entidade ({len(r)} concursos)"
    if len(r) < 3:
        r = [x[0] for x in con.execute(
            "SELECT racio FROM procedimentos WHERE competitivo=1 AND utilizavel=1 "
            "AND preco_base BETWEEN ? AND ? AND ano >= 2022", (valor / 2, valor * 2))]
        fonte = f"concursos de tamanho parecido ({len(r)})"
    p20, p50, p80 = np.percentile(r, [20, 50, 80])
    return p20, p50, p80, fonte


def _texto_caderno(num, link):
    from preparar_cadernos import descarregar, escolher_ce, pdfs_do_zip
    import io
    import pdfplumber
    texto_f = RAIZ / "dados" / "cadernos" / num / "caderno.txt"
    if not texto_f.exists():
        ce = escolher_ce(pdfs_do_zip(descarregar(num, link).read_bytes()))
        if not ce:
            return None
        with pdfplumber.open(io.BytesIO(ce[1])) as pdf:
            texto_f.write_text("\n".join(p.extract_text() or "" for p in pdf.pages), encoding="utf-8")
    return texto_f.read_text(encoding="utf-8")


def _perguntar(num, texto, modelo, tentativas=6):
    """Pergunta a um modelo Gemini, com cache por caderno e por modelo."""
    import extrair_cadernos
    cache = RAIZ / "dados" / "cadernos" / num / f"requisitos_{modelo}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    regras = json.loads((RAIZ / "fase3" / "verdade.json").read_text(encoding="utf-8"))["_regras"]
    extrair_cadernos.MODELO = modelo
    resp, _ = extrair_cadernos.perguntar(texto, regras, extrair_cadernos.chave(), tentativas)
    cache.write_text(json.dumps(resp, ensure_ascii=False, indent=2), encoding="utf-8")
    return resp


def requisitos(num, link):
    """Combinação dos dois modelos (Fase 3, 16/12/2026: 92% vs 90% só com o rápido).

    1. O modelo rápido lê o caderno todo (recall 100%, mas falsos "sim").
    2. Se disser "sim" à transmissão de pessoal ou a ISO, o modelo forte confirma esses dois
       campos: fica "sim" só se os dois concordarem. Se o forte não responder (quota grátis),
       fica a resposta do rápido, marcada como não confirmada.
    """
    texto = _texto_caderno(num, link)
    if texto is None:
        return None
    resp = dict(_perguntar(num, texto, MODELO_REQ))
    resp["confirmado"] = None
    if resp.get("transmissao_pessoal") or resp.get("certificacoes_iso"):
        try:
            forte = _perguntar(num, texto, MODELO_CONFIRMA, tentativas=1)  # sem esperas: se falhar, segue
            iso_forte = {re.sub(r"\D", "", str(x)) for x in forte.get("certificacoes_iso") or []}
            resp["transmissao_pessoal"] = bool(resp.get("transmissao_pessoal")) and bool(forte.get("transmissao_pessoal"))
            resp["certificacoes_iso"] = [x for x in resp.get("certificacoes_iso") or []
                                         if re.sub(r"\D", "", str(x)) in iso_forte]
            resp["confirmado"] = True
        except Exception:  # noqa: BLE001  (quota esgotada, serviço ocupado...)
            resp["confirmado"] = False
    return resp


def construir_perfis():
    """Perfis de todas as empresas, com todo o histórico (para a posição relativa)."""
    procs, conc = carregar()
    perfis = {}
    for idp, data_pub, ent, base, distrito in procs:
        for nif, ganhou in conc.get(idp, {}).items():
            perfis.setdefault(nif, Perfil()).adicionar(distrito, ent, base, date.fromisoformat(data_pub), ganhou)
    return perfis


def gerar(nif, com_requisitos=False, perfis=None, gravar=True):
    """Devolve o relatório em Markdown para a empresa com este NIF."""
    hoje = date.today()
    perfis = perfis or construir_perfis()
    if nif not in perfis:
        raise ValueError(f"NIF {nif} sem concursos públicos de limpeza no BASE.")
    eu = perfis[nif]

    con = sqlite3.connect(BD_BASE)
    nome = con.execute("SELECT nome FROM empresas WHERE nif=?", (nif,)).fetchone()[0]
    racios_vitorias = [r[1] for r in con.execute("""
        SELECT DISTINCT p.idprocedimento, p.racio FROM concorrentes k JOIN contratos c USING (idcontrato)
        JOIN procedimentos p ON p.idprocedimento = c.idprocedimento
        WHERE k.nif = ? AND k.ganhou = 1 AND p.competitivo = 1 AND p.utilizavel = 1""", (nif,))]
    dist_ent = distrito_das_entidades(con)

    abertos = concursos_abertos(hoje.isoformat())

    min_b, max_b = np.percentile(eu.bases, [10, 90])  # faixa habitual, não os extremos
    top_distritos = ", ".join(f"{d} ({n})" for d, n in eu.distritos.most_common(5) if d)
    linhas, blocos = [], []
    for c in abertos:
        num, ent, ent_nif, valor = c["num"], c["entidade"], c["entidade_nif"], c["valor"]
        prazo, link, titulo, fonte_c = c["prazo"], c["link"], c["titulo"], c["fonte"]
        distrito = dist_ent.get(ent_nif)
        notas = []
        regiao_ok = bool(distrito) and eu.distritos[distrito] > 0
        notas.append(f"{'✅' if regiao_ok else '❌'} região: {distrito or '?'} "
                     f"({eu.distritos[distrito] if distrito else 0} concursos seus lá)")
        tamanho_ok = valor is not None and min_b <= valor <= max_b
        notas.append(f"{'✅' if tamanho_ok else '❌'} tamanho: {euros(valor)} "
                     f"(faixa habitual: {euros(min_b)} a {euros(max_b)})")
        if ent_nif in eu.entidades_ganhas:
            notas.append("✅ já ganhou um concurso desta entidade (o fator que mais pesa)")
        elif ent_nif in eu.entidades:
            notas.append("✅ já concorreu a esta entidade")
        pont = {n: pf.pontuacao(distrito, ent_nif, valor or 0, hoje) for n, pf in perfis.items()}
        posicao = 1 + sum(1 for v in pont.values() if v > pont[nif])
        chance = next((f["chance"] for f in CHANCES if f["de"] <= posicao <= f["ate"]), None)
        notas.append(f"posição entre {len(perfis)} empresas: {posicao}.ª · chance estimada se concorrer: "
                     f"{chance:.0%} (média de um concorrente: {CHANCE_MEDIA:.0%})" if chance is not None
                     else f"posição entre {len(perfis)} empresas: {posicao}.ª")

        if regiao_ok and tamanho_ok and posicao <= TOP_CONCORRER:
            decisao = "✅ Concorrer"
        elif (regiao_ok or tamanho_ok) and posicao <= TOP_AVALIAR:
            decisao = "🤔 Avaliar"
        else:
            decisao = "❌ Não concorrer"

        preco_txt = "—"
        if valor:
            p20, p50, p80, fonte = intervalo_preco(con, ent_nif, valor)
            preco_txt = f"{euros(valor * p50)} ({euros(valor * p20)} a {euros(valor * p80)})"
            notas.append(f"preço: rácio {p50:.3f} [{p20:.3f}–{p80:.3f}] · fonte: {fonte}")
            if racios_vitorias:
                notas.append(f"a sua mediana quando ganha: {np.median(racios_vitorias):.3f} "
                             f"→ {euros(valor * np.median(racios_vitorias))}")

        if com_requisitos and decisao != "❌ Não concorrer":
            if link and "acingov.pt/acingovprod" in link:
                try:
                    req = requisitos(num, link)
                except Exception as e:  # noqa: BLE001
                    req, notas_req = None, f"erro: {type(e).__name__}"
                if req:
                    iso = ", ".join(req.get("certificacoes_iso") or []) or "nenhuma"
                    conf = {True: "transmissão e ISO confirmadas pelo modelo forte",
                            False: "⚠️ não confirmado (quota do modelo forte esgotada)",
                            None: "sem transmissão nem ISO a confirmar"}[req.get("confirmado")]
                    notas.append(
                        f"requisitos (Gemini, {conf}; confirmar no caderno): ISO {iso} · "
                        f"transmissão de pessoal {'SIM' if req.get('transmissao_pessoal') else 'não'} · "
                        f"produtos ecológicos {'sim' if req.get('produtos_ecologicos') else 'não'} · "
                        f"encarregado {'sim' if req.get('encarregado_obrigatorio') else 'não'} · "
                        f"visita obrigatória {'SIM' if req.get('visita_obrigatoria') else 'não'}")
            else:
                notas.append("requisitos: caderno fora da acingov (ex. Vortal, precisa de conta)")

        linhas.append(f"| {decisao} | {prazo} | {fonte_c} | {(ent or '')[:38]} | {euros(valor)} | {preco_txt} | "
                      f"{posicao}.ª | {f'{chance:.0%}' if chance is not None else '—'} |")
        blocos.append(f"### {decisao} · {ent} · prazo {prazo}\n\n"
                      f"{(titulo or '')[:160]}  \nAnúncio TED {num} · peças: {link or '—'}\n\n"
                      + "\n".join(f"- {n}" for n in notas) + "\n")
    con.close()

    texto = "\n".join([
        f"# {nome} (NIF {nif}) · concursos de limpeza abertos a {hoje:%d/%m/%Y}",
        "",
        "## Perfil público (BASE, concursos públicos de limpeza)",
        "",
        f"- Concursos a que concorreu: {len(eu.datas)} · ganhou: {eu.vitorias} "
        f"({eu.vitorias / len(eu.datas):.0%}) · último: {max(eu.datas):%m/%Y}",
        f"- Distritos onde mais concorre: {top_distritos}",
        f"- Tamanho dos concursos: {euros(min_b)} a {euros(max_b)} (mediana {euros(float(np.median(eu.bases)))})",
        f"- Rácio mediano quando ganha: "
        + (f"{np.median(racios_vitorias):.3f} ({len(racios_vitorias)} vitórias)" if racios_vitorias else "—"),
        "",
        "## Resumo",
        "",
        "| Decisão | Prazo | Fonte | Entidade | Valor estimado | Preço provável (intervalo) | Posição | Chance se concorrer |",
        "|---|---|---|---|---:|---|---:|---:|",
        *linhas,
        "",
        "Regra: ✅ concorrer se região e tamanho (faixa habitual, percentis 10–90) encaixam E a empresa "
        f"está no top-{TOP_CONCORRER} das ~{len(perfis)} empresas para esse concurso; 🤔 avaliar se um encaixa e "
        f"está no top-{TOP_AVALIAR}; ❌ nos outros casos. Preço provável = valor estimado × rácio mediano (intervalo: percentis 20–80).",
        "",
        "## Detalhe",
        "",
        *blocos,
    ])
    if gravar:
        PASTA.mkdir(parents=True, exist_ok=True)
        (PASTA / f"{nif}.md").write_text(texto, encoding="utf-8")
    return texto


def main():
    p = argparse.ArgumentParser()
    p.add_argument("nif")
    p.add_argument("--requisitos", action="store_true", help="ler os cadernos (acingov) com o Gemini")
    args = p.parse_args()
    print(gerar(args.nif, args.requisitos))


if __name__ == "__main__":
    main()
