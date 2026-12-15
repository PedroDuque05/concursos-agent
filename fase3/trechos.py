"""Fase 3, passo 2: trechos de cada caderno para fazer as respostas certas (à mão, pelo Claude).

Para cada campo procura palavras-chave no texto do caderno e guarda as janelas de texto
à volta (±180 caracteres, até 3 por campo) em dados/cadernos/<anúncio>/trechos.md.
As respostas certas são anotadas ANTES de ver o que o Gemini responde.
"""

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "dados" / "cadernos"
JANELA = 180
MAX_POR_CAMPO = 3

PALAVRAS = {
    "visita_obrigatoria": r"visita[rs]? (às|as|ao|aos|prévia|obrigat|ao local)|visitar as instala",
    "certificacoes_iso": r"ISO\s*\d{4,5}|SA\s?8000|NP\s?4427|certifica[çc][ãa]o",
    "produtos_ecologicos": r"r[óo]tulo ecol|ecol[óo]gic|ecolabel|ambientais tipo",
    "transmissao_pessoal": r"285\.?\s*º|transmiss[ãa]o (de|do|da) (estabelecimento|pessoal|empresa|unidade)|"
                           r"(manter|integrar|absorver) (os|o) (trabalhadores|pessoal)",
    "encarregado_obrigatorio": r"encarregad|supervisor|coordenador (técnico|de equipa|dos trabalhos|do serviço)",
}


def janelas(texto, padrao):
    partes = []
    for m in re.finditer(padrao, texto, re.I):
        a, b = max(0, m.start() - JANELA), min(len(texto), m.end() + JANELA)
        if partes and a <= partes[-1][1]:
            partes[-1][1] = b  # junta janelas sobrepostas
        else:
            partes.append([a, b])
    return partes


def main(numeros=None):
    pastas = sorted(p for p in PASTA.iterdir() if (p / "caderno.txt").exists())
    if numeros:
        pastas = [p for p in pastas if p.name in numeros]
    for pasta in pastas:
        texto = (pasta / "caderno.txt").read_text(encoding="utf-8")
        texto = re.sub(r"\s+", " ", texto)
        linhas = [f"# {pasta.name}"]
        for campo, padrao in PALAVRAS.items():
            js = janelas(texto, padrao)
            linhas.append(f"## {campo} ({len(js)})")
            for a, b in js[:MAX_POR_CAMPO]:
                linhas.append("> " + texto[a:b])
        (pasta / "trechos.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print(f"Trechos gerados para {len(pastas)} cadernos")


if __name__ == "__main__":
    main(sys.argv[1:])
