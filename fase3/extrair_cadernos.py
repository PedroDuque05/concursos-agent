"""Fase 3, passo 3: o Gemini extrai os requisitos dos cadernos e compara-se com fase3/verdade.json.

Para cada caderno anotado:
  - envia o texto completo (dados/cadernos/<n>/caderno.txt) ao Gemini, com as MESMAS regras
    usadas na anotação;
  - guarda a resposta em dados/gemini_cadernos/<modelo>/<n>.json (se já existir, não volta a pedir);
  - compara campo a campo: precisão e recall nos "sim", acerto global.

Uso: python fase3/extrair_cadernos.py [modelo]   (por omissão gemini-3.5-flash)
Saída: fase3/resultados_cadernos_<modelo>.md
"""

import json
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "cadernos"
VERDADE = Path(__file__).parent / "verdade.json"
MODELO = sys.argv[1] if len(sys.argv) > 1 else "gemini-3.5-flash"
SAIDA_JSON = RAIZ / "dados" / "gemini_cadernos" / MODELO
RESULTADOS = Path(__file__).parent / f"resultados_cadernos_{MODELO}.md"
MAX_CARACTERES = 400_000
BOOLEANOS = ["visita_obrigatoria", "produtos_ecologicos", "transmissao_pessoal", "encarregado_obrigatorio"]

ESQUEMA = {
    "type": "object",
    "properties": {
        "visita_obrigatoria": {"type": "boolean"},
        "certificacoes_iso": {"type": "array", "items": {"type": "string"},
                              "description": "só os números das normas, ex. ['9001','14001']"},
        "produtos_ecologicos": {"type": "boolean"},
        "transmissao_pessoal": {"type": "boolean"},
        "encarregado_obrigatorio": {"type": "boolean"},
        "justificacao": {"type": "string", "description": "uma frase curta por campo, com a cláusula"},
    },
    "required": BOOLEANOS + ["certificacoes_iso", "justificacao"],
}


def instrucao(regras):
    linhas = "\n".join(f"- {campo}: {regra}" for campo, regra in regras.items() if campo != "null")
    return (
        "És um analista de contratação pública. Lê o caderno de encargos de um concurso de "
        "limpeza e responde a cada campo seguindo EXATAMENTE estas regras:\n"
        f"{linhas}\n"
        "Usa só o que está no texto. Se o caderno não disser nada, responde false (ou lista vazia).\n\n"
        "CADERNO DE ENCARGOS:\n"
    )


def chave():
    import os
    if os.environ.get("GEMINI_API_KEY"):  # na nuvem (Streamlit / Actions) vem dos segredos
        return os.environ["GEMINI_API_KEY"]
    for linha in (RAIZ / ".env").read_text().splitlines():
        if linha.startswith("GEMINI_API_KEY="):
            return linha.split("=", 1)[1].strip()
    raise SystemExit("Falta GEMINI_API_KEY no .env")


def perguntar(texto, regras, k, tentativas=6):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent"
    corpo = {
        "contents": [{"parts": [{"text": instrucao(regras) + texto[:MAX_CARACTERES]}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseSchema": ESQUEMA, "temperature": 0},
    }
    for tentativa in range(tentativas):
        espera = 15 * 2**tentativa
        try:
            r = requests.post(url, headers={"x-goog-api-key": k}, json=corpo, timeout=300)
        except (requests.Timeout, requests.ConnectionError) as e:
            print(f"    Gemini sem resposta ({type(e).__name__}): espero {espera} s")
            time.sleep(espera)
            continue
        if r.status_code not in (429, 500, 503):
            break
        print(f"    Gemini {r.status_code}: espero {espera} s")
        time.sleep(espera)
    else:
        raise RuntimeError(f"Gemini não respondeu depois de {tentativas} tentativas")
    r.raise_for_status()
    resp = r.json()
    texto_resp = resp["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(texto_resp), resp.get("usageMetadata", {}).get("totalTokenCount", 0)


def normalizar_iso(lista):
    return {re.sub(r"\D", "", str(x)) or str(x).upper().replace(" ", "") for x in (lista or [])}


def main():
    verdade = json.loads(VERDADE.read_text(encoding="utf-8"))
    regras = verdade["_regras"]
    cadernos = {n: v for n, v in verdade.items() if not n.startswith("_")}
    SAIDA_JSON.mkdir(parents=True, exist_ok=True)
    k = chave()

    tokens = 0
    respostas = {}
    for i, num in enumerate(cadernos, 1):
        destino = SAIDA_JSON / f"{num}.json"
        if destino.exists():
            respostas[num] = json.loads(destino.read_text(encoding="utf-8"))
            continue
        texto = (PASTA / num / "caderno.txt").read_text(encoding="utf-8")
        print(f"{i:>2}. {num} ({len(texto):,} car.)")
        resposta, t = perguntar(texto, regras, k)
        tokens += t
        respostas[num] = resposta
        destino.write_text(json.dumps(resposta, ensure_ascii=False, indent=2), encoding="utf-8")
        time.sleep(8)  # ritmo calmo para o tier grátis

    # ---- comparação
    linhas_campo, desacordos = [], []
    total_certos = total_contados = 0
    for campo in BOOLEANOS + ["certificacoes_iso"]:
        vp = fp = fn = vn = 0
        for num, certo in cadernos.items():
            c = certo[campo]
            if c is None:
                continue
            g = respostas[num].get(campo)
            if campo == "certificacoes_iso":
                cs, gs = normalizar_iso(c), normalizar_iso(g)
                vp += len(cs & gs)
                fp += len(gs - cs)
                fn += len(cs - gs)
                igual = cs == gs
                vn += igual and not cs
            else:
                g = bool(g)
                vp += c and g
                fp += (not c) and g
                fn += c and (not g)
                vn += (not c) and (not g)
                igual = c == g
            total_contados += 1
            total_certos += igual
            if not igual:
                desacordos.append(f"| {num} | {campo} | {c} | {g} |")
        prec = vp / (vp + fp) if vp + fp else None
        rec = vp / (vp + fn) if vp + fn else None
        fmt = lambda x: "—" if x is None else f"{x:.0%}"  # noqa: E731
        linhas_campo.append(f"| {campo} | {vp} | {fp} | {fn} | {vn} | {fmt(prec)} | {fmt(rec)} |")

    texto = "\n".join([
        "# Fase 3: Gemini nos cadernos de encargos (limpeza, acingov)",
        "",
        f"- Data: {date.today():%d/%m/%Y} | Modelo: `{MODELO}` | temperatura 0",
        f"- Cadernos: {len(cadernos)} (respostas certas em fase3/verdade.json, anotadas antes de ver o Gemini)",
        f"- Tokens gastos nesta execução: {tokens:,}",
        f"- **Campos certos: {total_certos} / {total_contados} ({total_certos / total_contados:.0%})**",
        "",
        "VP = sim e sim; FP = Gemini diz sim, certo é não; FN = Gemini diz não, certo é sim; VN = não e não.",
        "Na lista ISO conta-se norma a norma.",
        "",
        "| Campo | VP | FP | FN | VN | Precisão | Recall |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *linhas_campo,
        "",
        "## Desacordos (a rever)",
        "",
        "| Caderno | Campo | Resposta certa | Gemini |",
        "|---|---|---|---|",
        *desacordos,
        "",
    ])
    RESULTADOS.write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
