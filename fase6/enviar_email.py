"""Fase 6: envia por e-mail o relatório diário de uma ou mais empresas.

Lê a configuração de variáveis de ambiente (no GitHub: Settings → Secrets and variables → Actions):
  EMAIL_REMETENTE      conta Gmail que envia (ex.: alguem@gmail.com)
  EMAIL_PALAVRA_PASSE  palavra-passe de aplicação do Gmail (16 letras), NÃO a palavra-passe normal
  EMAIL_DESTINO        para onde vai o relatório (pode ser o mesmo; vários separados por vírgula)
  EMPRESAS_NIF         NIF das empresas, separados por vírgula (ex.: 517640112)

Privacidade: o repositório e os registos do GitHub Actions são públicos. Este script NUNCA escreve
o relatório, os e-mails nem os NIF nos registos; só diz se enviou ou não.

Uso:
    python fase6/enviar_email.py               # envia (precisa das variáveis acima)
    python fase6/enviar_email.py --pre-visualizar ficheiro.html   # só grava o HTML, não envia
"""

import argparse
import os
import smtplib
import sys
from datetime import date
from email.message import EmailMessage
from pathlib import Path

import markdown

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "fase5"))
from relatorio_empresa import construir_perfis, gerar  # noqa: E402

LINK_APP = "https://concursos-agent-ttaosnb5fu3fsuc6xbfy5t.streamlit.app/"

ESTILO = """
<style>
 body { font-family: Arial, Helvetica, sans-serif; color: #1f2328; max-width: 980px; }
 table { border-collapse: collapse; font-size: 13px; margin: 8px 0 16px; }
 th, td { border: 1px solid #d0d7de; padding: 4px 8px; text-align: left; vertical-align: top; }
 th { background: #f6f8fa; }
 h1 { font-size: 20px; } h2 { font-size: 17px; margin-top: 24px; } h3 { font-size: 14px; margin-bottom: 4px; }
 li { font-size: 13px; }
 .nota { color: #57606a; font-size: 12px; }
</style>
"""


def html_do_relatorio(textos):
    corpo = "\n<hr>\n".join(markdown.markdown(t, extensions=["tables"]) for t in textos)
    return (f"<html><head><meta charset='utf-8'>{ESTILO}</head><body>{corpo}"
            f"<p class='nota'>Gerado automaticamente com dados públicos (TED, Portal BASE / Diário da República). "
            f"Apoio à decisão: confirmar sempre nas peças do procedimento. "
            f"Página web: <a href='{LINK_APP}'>{LINK_APP}</a></p></body></html>")


def resumo_assunto(textos):
    concorrer = sum(t.count("| ✅ Concorrer |") for t in textos)
    avaliar = sum(t.count("| 🤔 Avaliar |") for t in textos)
    return f"Concursos de limpeza {date.today():%d/%m/%Y}: {concorrer} para concorrer, {avaliar} para avaliar"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pre-visualizar", help="grava o HTML neste ficheiro e não envia")
    args = p.parse_args()

    nifs = [n.strip() for n in os.environ.get("EMPRESAS_NIF", "").split(",") if n.strip()]
    if not nifs:
        print("EMPRESAS_NIF não definido: nada a enviar.")
        return

    perfis = construir_perfis()
    textos = []
    for nif in nifs:
        try:
            textos.append(gerar(nif, com_requisitos=False, perfis=perfis, gravar=False))
        except ValueError:
            print(f"Uma das empresas configuradas não tem histórico no BASE (empresa n.º {nifs.index(nif) + 1}).")
    if not textos:
        print("Nenhum relatório gerado.")
        return
    html = html_do_relatorio(textos)
    assunto = resumo_assunto(textos)

    if args.pre_visualizar:
        Path(args.pre_visualizar).write_text(html, encoding="utf-8")
        print(f"Pré-visualização gravada. Assunto: {assunto}")
        return

    remetente = os.environ.get("EMAIL_REMETENTE")
    palavra_passe = os.environ.get("EMAIL_PALAVRA_PASSE")
    destino = os.environ.get("EMAIL_DESTINO") or remetente
    if not (remetente and palavra_passe):
        print("Faltam EMAIL_REMETENTE / EMAIL_PALAVRA_PASSE: e-mail não enviado.")
        sys.exit(1)

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = remetente
    msg["To"] = destino
    msg.set_content("\n\n".join(textos))           # versão em texto simples
    msg.add_alternative(html, subtype="html")       # versão bonita
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as smtp:
        smtp.login(remetente, palavra_passe.replace(" ", ""))
        smtp.send_message(msg)
    print(f"E-mail enviado: {len(textos)} relatório(s).")  # sem endereços nem NIF (registos públicos)


if __name__ == "__main__":
    main()
