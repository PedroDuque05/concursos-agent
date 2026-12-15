"""Fase 0.3: conseguimos descarregar os cadernos de encargos?

1. Pede ao TED os anúncios de limpeza (CPV 909*) de Portugal dos últimos 12 meses,
   com o link para as peças do procedimento (campo document-url-lot).
2. Conta em que plataformas estão (acingov, Vortal, ...).
3. Escolhe 20 anúncios ao acaso e tenta descarregar as peças, sem registo.
   Acessível = recebemos um ficheiro (ZIP, PDF, ...) e não uma página web.
4. Grava a tabela em fase0/resultados_cadernos.md e os ficheiros em dados/cadernos/.

Critério da Fase 0.3: >= 50% acessíveis.
"""

import random
import time
import zipfile
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

import requests

URL_TED = "https://api.ted.europa.eu/v3/notices/search"
RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "cadernos"
RESULTADOS = Path(__file__).parent / "resultados_cadernos.md"
AMOSTRA = 20
SEMENTE = 42  # para a amostra ao acaso ser sempre a mesma
NAVEGADOR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def pedir_pagina(query, token=None):
    corpo = {
        "query": query,
        "fields": ["publication-number", "publication-date", "classification-cpv",
                   "document-url-lot", "buyer-name"],
        "limit": 250,
        "paginationMode": "ITERATION",
    }
    if token:
        corpo["iterationNextToken"] = token
    for tentativa in range(8):
        r = requests.post(URL_TED, json=corpo, timeout=60)
        if r.status_code != 429:
            break
        time.sleep(int(r.headers.get("Retry-After", 0)) or 5 * 2**tentativa)
    r.raise_for_status()
    time.sleep(1)
    return r.json()


def anuncios_limpeza():
    inicio = date.today() - timedelta(days=365)
    query = (f"buyer-country=PRT AND notice-type=cn-standard "
             f"AND publication-date>={inicio:%Y%m%d}")
    todos, token = [], None
    while True:
        dados = pedir_pagina(query, token)
        lote = dados.get("notices", [])
        if not lote:
            break
        todos.extend(lote)
        print(f"  {len(todos)} / {dados['totalNoticeCount']}", end="\r")
        token = dados.get("iterationNextToken")
        if not token:
            break
    print()
    return [a for a in todos
            if any(c.startswith("909") for c in a.get("classification-cpv") or [])]


def plataforma(url):
    if not url:
        return "(sem link)"
    host = urlparse(url).netloc.lower()
    return host.removeprefix("www.")


def nome_comprador(a):
    nomes = a.get("buyer-name") or {}
    lista = nomes.get("por") or nomes.get("eng") or next(iter(nomes.values()), [""])
    return lista[0] if lista else ""


def tentar_descarregar(anuncio):
    """Devolve (resultado, detalhe). Guarda o ficheiro em dados/cadernos/<n>/."""
    links = anuncio.get("document-url-lot") or []
    if not links:
        return "sem link", ""
    url = links[0]
    if "acingov.pt" in url:
        # O TED guarda alguns links da acingov com "==" no fim; a acingov
        # responde 400 a esses e 200 ao mesmo link sem os "=".
        url = url.rstrip("=")
    try:
        r = requests.get(url, headers=NAVEGADOR, timeout=120, allow_redirects=True)
    except requests.RequestException as e:
        return "erro", type(e).__name__
    tipo = r.headers.get("content-type", "").split(";")[0]
    disp = r.headers.get("content-disposition", "")
    if r.status_code != 200:
        return "erro", f"HTTP {r.status_code}"
    if "html" in tipo and "attachment" not in disp:
        return "página web", f"{tipo}, {len(r.content) // 1024} KB"

    pasta = PASTA / anuncio["publication-number"]
    pasta.mkdir(parents=True, exist_ok=True)
    nome = disp.split("filename=")[-1].strip('"; ') if "filename=" in disp else "pecas"
    destino = pasta / nome
    destino.write_bytes(r.content)
    detalhe = f"{tipo}, {len(r.content) // 1024} KB"
    if zipfile.is_zipfile(destino):
        with zipfile.ZipFile(destino) as z:
            nomes = z.namelist()
        n_pdf = sum(n.lower().endswith(".pdf") for n in nomes)
        detalhe = f"ZIP com {len(nomes)} ficheiros ({n_pdf} PDF), {len(r.content) // 1024} KB"
    return "acessível", detalhe


def main():
    print("A pedir ao TED os anúncios dos últimos 12 meses...")
    limpeza = anuncios_limpeza()
    print(f"Anúncios de limpeza: {len(limpeza)}")

    plataformas = Counter(plataforma((a.get("document-url-lot") or [None])[0]) for a in limpeza)

    random.seed(SEMENTE)
    amostra = random.sample(limpeza, min(AMOSTRA, len(limpeza)))
    linhas_amostra = []
    contagem = Counter()
    for i, a in enumerate(amostra, 1):
        resultado, detalhe = tentar_descarregar(a)
        contagem[resultado] += 1
        plat = plataforma((a.get("document-url-lot") or [None])[0])
        print(f"  {i:>2}. {a['publication-number']:<12} {plat:<22} {resultado:<11} {detalhe}")
        linhas_amostra.append(
            f"| {a['publication-number']} | {nome_comprador(a)[:50]} | {plat} | {resultado} | {detalhe} |"
        )

    n_ok = contagem["acessível"]
    texto = "\n".join([
        "# Fase 0.3: acesso aos cadernos de encargos (limpeza)",
        "",
        f"- Data: {date.today():%d/%m/%Y}",
        f"- Anúncios de limpeza (CPV 909*) no TED, últimos 12 meses: {len(limpeza)}",
        f"- Amostra ao acaso: {len(amostra)} anúncios (semente {SEMENTE})",
        f"- **Acessíveis sem registo: {n_ok} / {len(amostra)} ({n_ok / len(amostra):.0%})**",
        "- Critério: ≥ 50% → " + ("✅ cumprido" if n_ok / len(amostra) >= 0.5 else "❌ não cumprido"),
        "",
        "## Plataformas (todos os anúncios de limpeza)",
        "",
        "| Plataforma | Anúncios | % |",
        "|---|---:|---:|",
        *[f"| {p} | {n} | {n / len(limpeza):.0%} |" for p, n in plataformas.most_common()],
        "",
        "## Amostra de 20",
        "",
        "| Anúncio | Comprador | Plataforma | Resultado | Detalhe |",
        "|---|---|---|---|---|",
        *linhas_amostra,
        "",
    ])
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
