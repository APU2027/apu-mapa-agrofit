"""Proposta independente, sem alteracao de cloud_agricola.py ou dos feeds.
Mantem a heuristica existente. Acrescenta limites de confianca por fonte.
A pontuacao nao mede risco agronomico, e nenhum valor autoriza aplicacao.
"""
import datetime as dt
import cloud_agricola as base

def analyse(raw, dc, nasa, n):
    a, b = base.analyse(raw, dc, nasa, n)
    cautions = []
    # O feed pode estar indisponivel ou desatualizado. Nao confundir com ausencia
    # confirmada de alertas; o codigo -1 permanece, sem simular alerta oficial.
    if a["dc"] == -1:
        cautions.append("Consulta de alertas indisponivel; confira fonte oficial.")
    current_time = dt.datetime.fromisoformat(raw["current"]["time"]).replace(tzinfo=base.TZ).timestamp()
    # Limite de qualidade da coleta, nao limite de operacao agricola.
    if n - current_time > 3600 or current_time > n + 60:
        cautions.append("Dado meteorologico atual atrasado ou adiantado; confira horario.")
    if cautions:
        # Tetos meramente indicativos, escolhidos para impedir nota alta com
        # incerteza de entrada. Nao alterar risco meteorologico nem codigo de dica.
        a["score"] = min(a["score"], 59)
        for key in ("plant", "spray", "harvest"):
            a[key] = max(a[key], 1)
    b.update(a)
    b["quality"] = {"status":"atencao" if cautions else "dados_validos",
                   "observacoes":cautions,
                   "current_age_seconds":int(n-current_time),
                   "nasa_history_available":nasa is not None,
                   "note":"Qualidade da entrada, nao garantia de seguranca. NASA historica nao mede umidade local."}
    return a,b
