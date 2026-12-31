"""
Backend em Python (Flask) para o Plano Canadá 2026–2036.
Serve o arquivo index.html e fornece endpoints de API em JSON para
cálculos de progresso das fases, Fundo Canadá (com cotação CAD/BRL ao vivo)
e níveis de idioma.

Como executar localmente:
1. pip install flask
2. python app.py
3. Acesse http://127.0.0.1:5000 no navegador
"""

from flask import Flask, jsonify, request, send_from_directory
import urllib.request
import json
import os

app = Flask(__name__, static_folder=".")


def obter_cotacao_cad_brl(fallback: float = 4.10) -> float:
    """Consulta a cotação atual do Dólar Canadense (CAD -> BRL) em tempo real."""
    try:
        with urllib.request.urlopen(
            "https://economia.awesomeapi.com.br/last/CAD-BRL", timeout=5
        ) as resp:
            dados = json.loads(resp.read().decode("utf-8"))
            return round(float(dados["CADBRL"]["bid"]), 2)
    except Exception:
        return fallback


def calcular_progresso_geral(fases: list[dict]) -> dict:
    """Calcula o percentual geral e quantas fases estão 100% concluídas."""
    total_tarefas = 0
    concluidas = 0
    fases_concluidas = 0

    for fase in fases:
        tarefas = fase.get("tasks", [])
        total_tarefas += len(tarefas)
        feitas_na_fase = sum(1 for t in tarefas if t.get("done"))
        concluidas += feitas_na_fase
        if len(tarefas) > 0 and feitas_na_fase == len(tarefas):
            fases_concluidas += 1

    percentual = round((concluidas / total_tarefas) * 100) if total_tarefas else 0
    return {
        "concluidas": concluidas,
        "total": total_tarefas,
        "percentual": percentual,
        "fases_concluidas": fases_concluidas,
    }


def calcular_fundo_canada(transacoes: list[dict], meta_cad: float = 60000, cad_para_brl: float = 4.10) -> dict:
    """Calcula saldo em CAD, conversão em BRL, quanto falta e percentual da meta."""
    saldo = sum(
        float(tx.get("amount", 0)) if tx.get("type") == "deposit" else -float(tx.get("amount", 0))
        for tx in transacoes
    )
    pct = min(100, round((saldo / meta_cad) * 100, 1)) if meta_cad > 0 else 0
    return {
        "saldo_cad": round(saldo, 2),
        "saldo_brl": round(saldo * cad_para_brl, 2),
        "cotacao_cad_brl": cad_para_brl,
        "falta_cad": max(0, round(meta_cad - saldo, 2)),
        "progresso_pct": pct,
    }


def verificar_idiomas(ingles_clb: int, frances_nclc: int) -> dict:
    """Avalia se os níveis de inglês e francês atingem as metas do Express Entry."""
    return {
        "ingles_meta_atingida": ingles_clb >= 9,
        "bonus_bilingue_frances": frances_nclc >= 7,
        "faltam_niveis_ingles": max(0, 9 - ingles_clb),
        "faltam_niveis_frances": max(0, 7 - frances_nclc),
    }


@app.route("/")
def serve_index():
    """Entrega o frontend index.html."""
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), "index.html")


@app.route("/api/cotacao-cad", methods=["GET"])
def api_cotacao_cad():
    """Retorna a cotação atual do Dólar Canadense em BRL."""
    return jsonify({"cad_brl": obter_cotacao_cad_brl()})


@app.route("/api/resumo", methods=["POST"])
def api_resumo():
    """Recebe o estado atual do app em JSON e devolve os cálculos feitos em Python."""
    dados = request.get_json(silent=True) or {}
    fases = dados.get("phases", [])
    fundo = dados.get("fund", {})
    idiomas = dados.get("languages", [])

    en_clb = next((i.get("currentLevel", 0) for i in idiomas if i.get("id") == "en"), 0)
    fr_nclc = next((i.get("currentLevel", 0) for i in idiomas if i.get("id") == "fr"), 0)
    cotacao = obter_cotacao_cad_brl(float(fundo.get("rate", 4.10)))

    return jsonify({
        "progresso": calcular_progresso_geral(fases),
        "fundo": calcular_fundo_canada(
            fundo.get("transactions", []),
            float(fundo.get("goal", 60000)),
            cotacao,
        ),
        "idiomas": verificar_idiomas(int(en_clb), int(fr_nclc)),
    })


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)