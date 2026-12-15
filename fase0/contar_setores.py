"""Fase 0.1: contar os concursos portugueses no TED por setor (divisão CPV).

Pede à API do TED todos os anúncios de concurso (cn-standard) de Portugal
publicados nos últimos 12 meses, conta-os por divisão CPV e grava a tabela
em fase0/resultados.md.

Regra de contagem: cada anúncio conta UMA vez em cada divisão onde tem pelo
menos um CPV. Um anúncio com CPV 90910000 e 79000000 conta em "90" e em "79".
Por isso a soma das linhas é maior do que o total de anúncios.
"""

import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import requests

URL = "https://api.ted.europa.eu/v3/notices/search"
POR_PAGINA = 250
SEMANAS = 52

# Nomes das divisões CPV mais comuns (para a tabela ficar legível).
NOMES = {
    "03": "Agricultura e pesca", "09": "Combustíveis e energia",
    "14": "Minérios e metais de base", "16": "Máquinas agrícolas",
    "19": "Couro, têxteis, plásticos e borracha", "24": "Produtos químicos",
    "15": "Alimentação e bebidas", "18": "Vestuário", "22": "Impressos",
    "30": "Equipamento de escritório e informático", "31": "Material elétrico",
    "32": "Rádio, TV e telecomunicações", "33": "Equipamento médico e farmacêutico",
    "34": "Veículos e transportes", "35": "Segurança e defesa",
    "37": "Instrumentos musicais e desporto", "38": "Equipamento de laboratório",
    "39": "Mobiliário", "42": "Máquinas industriais", "43": "Máquinas de construção",
    "44": "Materiais de construção", "45": "Obras de construção",
    "48": "Software", "50": "Reparação e manutenção", "51": "Instalação",
    "55": "Hotelaria e restauração", "60": "Transportes", "63": "Serviços de transporte auxiliares",
    "64": "Correios e telecomunicações", "65": "Serviços públicos (água, energia)",
    "66": "Serviços financeiros e seguros", "70": "Serviços imobiliários",
    "71": "Arquitetura e engenharia", "72": "Serviços de informática",
    "73": "Investigação e desenvolvimento", "75": "Administração pública",
    "76": "Serviços petrolíferos", "77": "Agricultura e jardinagem (serviços)",
    "79": "Serviços às empresas (consultoria, etc.)", "80": "Ensino e formação",
    "85": "Saúde e ação social", "90": "Resíduos, limpeza e ambiente",
    "92": "Cultura, desporto e lazer", "98": "Outros serviços",
    "909": "  ↳ Limpeza (dentro de 90)",
}


def pedir_pagina(query, token=None):
    """Faz um pedido à API e devolve o JSON da resposta."""
    corpo = {
        "query": query,
        "fields": ["publication-number", "classification-cpv"],
        "limit": POR_PAGINA,
        "paginationMode": "ITERATION",
    }
    if token:
        corpo["iterationNextToken"] = token
    # A API limita os pedidos seguidos (erro 429). Esperamos e tentamos de novo.
    for tentativa in range(8):
        resposta = requests.post(URL, json=corpo, timeout=60)
        if resposta.status_code != 429:
            break
        espera = int(resposta.headers.get("Retry-After", 0)) or 5 * 2**tentativa
        print(f"\n  429 (demasiados pedidos): espero {espera} s e tento de novo")
        time.sleep(espera)
    resposta.raise_for_status()
    time.sleep(1)  # pausa entre pedidos, para não chegar ao limite
    return resposta.json()


def todos_os_anuncios(query):
    """Percorre todas as páginas e devolve a lista completa de anúncios."""
    anuncios, token = [], None
    while True:
        dados = pedir_pagina(query, token)
        lote = dados.get("notices", [])
        if not lote:
            break
        anuncios.extend(lote)
        print(f"  {len(anuncios)} / {dados['totalNoticeCount']} anúncios", end="\r")
        token = dados.get("iterationNextToken")
        if not token:
            break
    print()
    return anuncios, dados["totalNoticeCount"]


def contar(anuncios):
    """Conta cada anúncio uma vez por divisão CPV (e 909 para limpeza)."""
    contagem = Counter()
    for a in anuncios:
        cpvs = a.get("classification-cpv") or []
        setores = {c[:2] for c in cpvs}
        if any(c.startswith("909") for c in cpvs):
            setores.add("909")
        contagem.update(setores)
    return contagem


def tabela(contagem):
    """Constrói a tabela em Markdown, ordenada por número de anúncios."""
    linhas = [
        "| Divisão | Setor | Anúncios (12 meses) | Por semana | ≥ 3/semana? |",
        "|---|---|---:|---:|:---:|",
    ]
    for setor, n in sorted(contagem.items(), key=lambda x: -x[1]):
        por_semana = n / SEMANAS
        ok = "✅" if por_semana >= 3 else ""
        linhas.append(
            f"| {setor} | {NOMES.get(setor, '?')} | {n} | {por_semana:.1f} | {ok} |"
        )
    return "\n".join(linhas)


def main():
    hoje = date.today()
    inicio = hoje - timedelta(days=365)
    query = (
        "buyer-country=PRT AND notice-type=cn-standard "
        f"AND publication-date>={inicio:%Y%m%d}"
    )
    print(f"A pedir ao TED: {query}")
    anuncios, total_api = todos_os_anuncios(query)
    sem_cpv = sum(1 for a in anuncios if not a.get("classification-cpv"))
    contagem = contar(anuncios)

    texto = (
        f"# Fase 0.1: concursos portugueses no TED por setor\n\n"
        f"- Data da recolha: {hoje:%d/%m/%Y}\n"
        f"- Período: {inicio:%d/%m/%Y} a {hoje:%d/%m/%Y}\n"
        f"- Pedido: `{query}`\n"
        f"- Anúncios recebidos: {len(anuncios)} (a API indicou {total_api})\n"
        f"- Anúncios sem CPV: {sem_cpv}\n"
        f"- Regra: cada anúncio conta uma vez em cada divisão CPV que tem, "
        f"por isso a soma das linhas é maior do que o total.\n"
        f"- Critério: ≥ 3 anúncios por semana (= ≥ {3 * SEMANAS} por ano).\n\n"
        f"{tabela(contagem)}\n"
    )
    destino = Path(__file__).parent / "resultados.md"
    destino.write_text(texto, encoding="utf-8")
    print(texto)
    print(f"Gravado em {destino}")


if __name__ == "__main__":
    main()
