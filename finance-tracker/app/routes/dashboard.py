from calendar import month_abbr
from datetime import date
from decimal import Decimal

from flask import Blueprint, render_template, jsonify
from flask_login import login_required, current_user

from app import db
from app.models import Transacao, Categoria


def _intervalo_mes(ano, mes):
    """Retorna (inicio, inicio_do_proximo_mes) para filtrar por data sem extract()."""
    inicio = date(ano, mes, 1)
    if mes == 12:
        fim = date(ano + 1, 1, 1)
    else:
        fim = date(ano, mes + 1, 1)
    return inicio, fim

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def index():
    hoje = date.today()

    inicio_mes, fim_mes = _intervalo_mes(hoje.year, hoje.month)
    transacoes_mes = Transacao.query.filter(
        Transacao.usuario_id == current_user.id,
        Transacao.data >= inicio_mes,
        Transacao.data < fim_mes,
    ).all()

    receitas_mes = sum((t.valor for t in transacoes_mes if t.tipo == "receita"), Decimal("0"))
    despesas_mes = sum((t.valor for t in transacoes_mes if t.tipo == "despesa"), Decimal("0"))

    todas = Transacao.query.filter_by(usuario_id=current_user.id).all()
    saldo_total = sum((t.valor if t.tipo == "receita" else -t.valor for t in todas), Decimal("0"))

    ultimas = (
        Transacao.query.filter_by(usuario_id=current_user.id)
        .order_by(Transacao.data.desc(), Transacao.id.desc())
        .limit(6)
        .all()
    )

    return render_template(
        "dashboard.html",
        receitas_mes=receitas_mes,
        despesas_mes=despesas_mes,
        saldo_mes=receitas_mes - despesas_mes,
        saldo_total=saldo_total,
        ultimas=ultimas,
    )


@dashboard_bp.route("/api/gastos-por-categoria")
@login_required
def gastos_por_categoria():
    hoje = date.today()
    inicio_mes, fim_mes = _intervalo_mes(hoje.year, hoje.month)
    resultado = (
        db.session.query(Categoria.nome, db.func.sum(Transacao.valor))
        .join(Transacao, Transacao.categoria_id == Categoria.id)
        .filter(
            Transacao.usuario_id == current_user.id,
            Transacao.tipo == "despesa",
            Transacao.data >= inicio_mes,
            Transacao.data < fim_mes,
        )
        .group_by(Categoria.nome)
        .all()
    )
    return jsonify(
        {
            "labels": [nome for nome, _ in resultado],
            "valores": [float(valor) for _, valor in resultado],
        }
    )


@dashboard_bp.route("/api/evolucao-mensal")
@login_required
def evolucao_mensal():
    hoje = date.today()
    meses = []
    receitas = []
    despesas = []

    ano, mes = hoje.year, hoje.month
    sequencia = []
    for i in range(5, -1, -1):
        m = mes - i
        a = ano
        while m <= 0:
            m += 12
            a -= 1
        sequencia.append((a, m))

    inicio_janela = date(sequencia[0][0], sequencia[0][1], 1)
    _, fim_janela = _intervalo_mes(sequencia[-1][0], sequencia[-1][1])

    registros = Transacao.query.filter(
        Transacao.usuario_id == current_user.id,
        Transacao.data >= inicio_janela,
        Transacao.data < fim_janela,
    ).all()

    por_mes = {}
    for t in registros:
        chave = (t.data.year, t.data.month)
        acumulado = por_mes.setdefault(chave, {"receita": Decimal("0"), "despesa": Decimal("0")})
        if t.tipo in acumulado:
            acumulado[t.tipo] += t.valor

    for ano_ref, mes_ref in sequencia:
        acumulado = por_mes.get((ano_ref, mes_ref), {"receita": Decimal("0"), "despesa": Decimal("0")})
        meses.append(f"{month_abbr[mes_ref]}/{str(ano_ref)[2:]}")
        receitas.append(float(acumulado["receita"]))
        despesas.append(float(acumulado["despesa"]))

    return jsonify({"meses": meses, "receitas": receitas, "despesas": despesas})
