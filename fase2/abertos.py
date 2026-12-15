"""Fase 2: lista única de concursos de limpeza abertos, de duas fontes.

  - TED (db/ted.sqlite): diário, concursos acima dos limiares europeus;
  - anúncios nacionais do BASE (base/anuncios/*.jsonl): semanal, inclui os concursos pequenos.

Repetidos (o mesmo concurso nas duas fontes) ficam com a versão do TED. Regra de repetido:
o mesmo link das peças, ou o mesmo NIF da entidade com o mesmo preço base (arredondado ao euro).
"""

import json
import re
import sqlite3
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BD_TED = RAIZ / "db" / "ted.sqlite"
PASTA_BASE = RAIZ / "base" / "anuncios"


def normalizar_link(link):
    if not isinstance(link, str) or not link.strip():
        return None
    link = link.strip().rstrip("=").rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", link, flags=re.I)


def _preco(valor):
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _criterio_base(a):
    fatores = {(l.get("criterioAquisicaoTipoFator") or "").lower() for l in a.get("Lotes") or []}
    fatores.discard("")
    if not fatores or fatores == {"preço"}:
        return "price"
    return "price,quality"


def concursos_abertos(hoje):
    """Lista de dicionários, ordenada pelo prazo. hoje = 'AAAA-MM-DD'."""
    abertos, vistos_link, vistos_nif = [], set(), set()

    con = sqlite3.connect(BD_TED)
    for num, ent, nif, valor, prazo, link, titulo, crit in con.execute("""
            SELECT publication_number, entidade, entidade_nif, valor_estimado, prazo_propostas,
                   link_pecas, titulo, criterio
            FROM anuncios WHERE cpvs LIKE '%"909%'"""):
        # Guarda as chaves de TODOS (também fechados), para não repetir na fonte nacional.
        if normalizar_link(link):
            vistos_link.add(normalizar_link(link))
        vistos_nif.add((nif, round(valor or -1)))
        if prazo and prazo >= hoje:
            abertos.append({"fonte": "TED", "num": num, "entidade": ent, "entidade_nif": nif,
                            "valor": valor, "prazo": prazo, "link": link, "titulo": titulo,
                            "criterio": crit})
    con.close()

    for ficheiro in sorted(PASTA_BASE.glob("*.jsonl")):
        for linha in ficheiro.read_text(encoding="utf-8").splitlines():
            a = json.loads(linha)
            prazo = a.get("DataLimitePropostas")
            if not prazo or prazo < hoje:
                continue
            valor = _preco(a.get("PrecoBase"))
            link = a.get("PecasProcedimento")
            if normalizar_link(link) in vistos_link or (a.get("nifEntidade"), round(valor or -1)) in vistos_nif:
                continue
            abertos.append({"fonte": "DR", "num": a.get("nAnuncio"), "entidade": a.get("designacaoEntidade"),
                            "entidade_nif": a.get("nifEntidade"), "valor": valor, "prazo": prazo,
                            "link": link, "titulo": a.get("descricaoAnuncio"),
                            "criterio": _criterio_base(a)})
    return sorted(abertos, key=lambda x: x["prazo"])
