"""Fase 0.4: o Gemini grátis extrai bem os dados de um anúncio?

1. Escolhe 10 anúncios de limpeza (CPV 909*) do TED, ao acaso.
2. Descarrega o PDF do anúncio em português e tira o texto (pdfplumber).
3. Pede ao Gemini um JSON com 8 campos.
4. Compara com os campos estruturados que o próprio TED publica (a "resposta certa").
5. Grava a tabela em fase0/resultados_gemini.md e os JSON em dados/gemini/.

Critério da Fase 0.4: >= 70% de campos corretos.
"""

import io
import json
import random
import re
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path

import pdfplumber
import requests

sys.path.insert(0, str(Path(__file__).parent))
from cadernos_limpeza import anuncios_limpeza  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "gemini"
RESULTADOS = Path(__file__).parent / "resultados_gemini.md"
MODELO = "gemini-flash-latest"
N = 10
SEMENTE = 7
URL_TED = "https://api.ted.europa.eu/v3/notices/search"

CAMPOS_TED = [
    "publication-number", "buyer-name", "classification-cpv", "estimated-value-proc",
    "estimated-value-lot", "deadline-receipt-tender-date-lot", "duration-period-value-lot",
    "duration-period-unit-lot", "award-criterion-type-lot", "guarantee-required-lot",
    "guarantee-required-description-lot",
]

# O que pedimos ao Gemini (formato JSON obrigatório).
ESQUEMA = {
    "type": "object",
    "properties": {
        "entidade": {"type": "string", "description": "Nome da entidade adjudicante"},
        "cpv_principal": {"type": "string", "description": "Código CPV principal, 8 dígitos, sem o dígito de controlo"},
        "valor_estimado_eur": {"type": "number", "description": "Valor estimado total do procedimento, sem IVA, em euros"},
        "prazo_propostas": {"type": "string", "description": "Data limite de receção das propostas, AAAA-MM-DD"},
        "duracao_meses": {"type": "number", "description": "Duração do contrato em meses (sem renovações)"},
        "criterio": {"type": "string", "enum": ["preco", "qualidade_preco", "custo"],
                     "description": "preco = só o preço conta; qualidade_preco = há fatores de qualidade"},
        "caucao_exigida": {"type": "boolean"},
        "caucao_percentagem": {"type": "number", "description": "Percentagem da caução; 0 se não houver"},
    },
    "required": ["entidade", "cpv_principal", "valor_estimado_eur", "prazo_propostas",
                 "duracao_meses", "criterio", "caucao_exigida", "caucao_percentagem"],
}

INSTRUCAO = (
    "És um assistente de contratação pública. Lê o anúncio de concurso abaixo e "
    "extrai os campos pedidos. Usa só o que está no texto. Se houver vários lotes, "
    "dá o valor total do procedimento e a duração e o prazo do primeiro lote.\n\n"
    "ANÚNCIO:\n"
)


def chave():
    for linha in (RAIZ / ".env").read_text().splitlines():
        if linha.startswith("GEMINI_API_KEY="):
            return linha.split("=", 1)[1].strip()
    raise SystemExit("Falta GEMINI_API_KEY no .env")


def dados_ted(numeros):
    corpo = {"query": f"publication-number IN ({' '.join(numeros)})",
             "fields": CAMPOS_TED, "limit": len(numeros)}
    r = requests.post(URL_TED, json=corpo, timeout=60)
    r.raise_for_status()
    return {a["publication-number"]: a for a in r.json()["notices"]}


def texto_do_pdf(numero):
    url = f"https://ted.europa.eu/pt/notice/{numero}/pdf"
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    with pdfplumber.open(io.BytesIO(r.content)) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


def perguntar_gemini(texto, k):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
    corpo = {
        "contents": [{"parts": [{"text": INSTRUCAO + texto}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseSchema": ESQUEMA, "temperature": 0},
    }
    for tentativa in range(6):
        r = requests.post(url, headers={"x-goog-api-key": k}, json=corpo, timeout=180)
        if r.status_code not in (429, 500, 503):
            break
        espera = 10 * 2**tentativa
        print(f"    Gemini {r.status_code}: espero {espera} s")
        time.sleep(espera)
    r.raise_for_status()
    resp = r.json()
    uso = resp.get("usageMetadata", {})
    return json.loads(resp["candidates"][0]["content"]["parts"][0]["text"]), uso


# ---------- a "resposta certa" a partir dos campos do TED ----------

def normalizar(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]", " ", s).split()


def verdade(a):
    nomes = a.get("buyer-name") or {}
    entidade = (nomes.get("por") or next(iter(nomes.values()), [""]))[0]
    valor = a.get("estimated-value-proc")
    if valor is None and a.get("estimated-value-lot"):
        valor = sum(float(v) for v in a["estimated-value-lot"])
    dur, unid = (a.get("duration-period-value-lot") or [None])[0], (a.get("duration-period-unit-lot") or [None])[0]
    meses = None
    if dur is not None:
        meses = {"MONTH": 1, "YEAR": 12, "DAY": 1 / 30}.get(unid, None)
        meses = round(float(dur) * meses, 1) if meses else None
    crit = set(a.get("award-criterion-type-lot") or [])
    if not crit:
        criterio = None
    elif crit == {"price"}:
        criterio = "preco"
    elif crit == {"cost"}:
        criterio = "custo"
    else:
        criterio = "qualidade_preco"
    caucao = (a.get("guarantee-required-lot") or [None])[0]
    desc = " ".join((a.get("guarantee-required-description-lot") or {}).get("por", []))
    pct = re.search(r"(\d+(?:[.,]\d+)?)\s*%", desc)
    return {
        "entidade": entidade,
        "cpv_principal": (a.get("classification-cpv") or [None])[0],
        "valor_estimado_eur": float(valor) if valor is not None else None,
        "prazo_propostas": ((a.get("deadline-receipt-tender-date-lot") or [""])[0] or "")[:10] or None,
        "duracao_meses": meses,
        "criterio": criterio,
        "caucao_exigida": None if caucao is None else caucao == "true",
        "caucao_percentagem": float(pct.group(1).replace(",", ".")) if pct else (0.0 if caucao == "false" else None),
    }


def igual(campo, certo, gemini):
    """True/False, ou None quando o TED não tem a resposta (não conta)."""
    if certo is None:
        return None
    if gemini is None:
        return False
    if campo == "entidade":
        a, b = set(normalizar(certo)), set(normalizar(gemini))
        return len(a & b) / max(len(a), 1) >= 0.8
    if campo == "cpv_principal":
        return str(gemini).replace("-", "")[:8] == certo[:8]
    if campo == "valor_estimado_eur":
        return abs(float(gemini) - certo) <= max(1.0, certo * 0.001)
    if campo in ("duracao_meses", "caucao_percentagem"):
        return abs(float(gemini) - certo) < 0.05
    return gemini == certo


def main():
    k = chave()
    PASTA.mkdir(parents=True, exist_ok=True)
    print("A escolher anúncios de limpeza...")
    limpeza = anuncios_limpeza()
    random.seed(SEMENTE)
    escolhidos = [a["publication-number"] for a in random.sample(limpeza, N)]
    ted = dados_ted(escolhidos)

    linhas, certos, contados, tokens = [], 0, 0, 0
    por_campo = {c: [0, 0] for c in ESQUEMA["properties"]}
    for i, numero in enumerate(escolhidos, 1):
        print(f"{i:>2}. {numero}")
        texto = texto_do_pdf(numero)
        extraido, uso = perguntar_gemini(texto, k)
        tokens += uso.get("totalTokenCount", 0)
        certo = verdade(ted[numero])
        (PASTA / f"{numero}.json").write_text(json.dumps(
            {"gemini": extraido, "ted": certo, "caracteres_texto": len(texto)},
            ensure_ascii=False, indent=2), encoding="utf-8")
        for campo in ESQUEMA["properties"]:
            ok = igual(campo, certo[campo], extraido.get(campo))
            simbolo = "—" if ok is None else ("✅" if ok else "❌")
            if ok is not None:
                contados += 1
                certos += ok
                por_campo[campo][0] += ok
                por_campo[campo][1] += 1
            linhas.append(f"| {numero} | {campo} | {certo[campo]} | {extraido.get(campo)} | {simbolo} |")
        time.sleep(5)  # ritmo calmo para o tier grátis

    taxa = certos / contados
    texto = "\n".join([
        "# Fase 0.4: extração com o Gemini (anúncios de limpeza)",
        "",
        f"- Data: {date.today():%d/%m/%Y} | Modelo: `{MODELO}` | temperatura 0",
        f"- Anúncios: {N} ao acaso (semente {SEMENTE}); texto do PDF do anúncio em português",
        "- Resposta certa: campos estruturados publicados pelo TED",
        f"- Tokens gastos: {tokens} (≈ {tokens // N} por anúncio)",
        f"- **Campos corretos: {certos} / {contados} ({taxa:.0%})**",
        "- Critério: ≥ 70% → " + ("✅ cumprido" if taxa >= 0.7 else "❌ não cumprido"),
        "- \"—\" = o TED não tem esse campo neste anúncio (não conta).",
        "",
        "## Por campo",
        "",
        "| Campo | Certos | Contados | % |",
        "|---|---:|---:|---:|",
        *[f"| {c} | {a} | {b} | {a / b:.0%} |" if b else f"| {c} | 0 | 0 | — |"
          for c, (a, b) in por_campo.items()],
        "",
        "## Detalhe",
        "",
        "| Anúncio | Campo | TED (certo) | Gemini | |",
        "|---|---|---|---|---|",
        *linhas,
        "",
    ])
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
