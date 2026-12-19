from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import extract

from app import db
from app.models import Categoria, Meta, OrcamentoMensal, Transacao


planejamento_bp = Blueprint("planejamento", __name__, url_prefix="/planejamento")


def _decimal(form, campo):
    try:
        valor = Decimal(form.get(campo, "").replace(",", "."))
        return valor if valor >= 0 else None
    except (AttributeError, InvalidOperation):
        return None


def _data(valor):
    if not valor:
        return None
    try:
        return datetime.strptime(valor, "%Y-%m-%d").date()
    except ValueError:
        return None


@planejamento_bp.route("/metas")
@login_required
def metas():
    metas_usuario = Meta.query.filter_by(usuario_id=current_user.id).order_by(Meta.prazo.asc().nullslast()).all()
    return render_template("metas.html", metas=metas_usuario)


@planejamento_bp.route("/metas/nova", methods=["POST"])
@login_required
def nova_meta():
    titulo = request.form.get("titulo", "").strip()
    alvo = _decimal(request.form, "valor_alvo")
    atual = _decimal(request.form, "valor_atual")
    prazo = _data(request.form.get("prazo", ""))

    if not titulo or alvo is None or alvo <= 0 or atual is None:
        flash("Preencha o título e valores válidos para a meta.", "error")
        return redirect(url_for("planejamento.metas"))

    db.session.add(Meta(
        titulo=titulo,
        valor_alvo=alvo,
        valor_atual=atual,
        prazo=prazo,
        usuario_id=current_user.id,
    ))
    db.session.commit()
    flash("Meta adicionada.", "success")
    return redirect(url_for("planejamento.metas"))


@planejamento_bp.route("/metas/<int:meta_id>/atualizar", methods=["POST"])
@login_required
def atualizar_meta(meta_id):
    meta = Meta.query.filter_by(id=meta_id, usuario_id=current_user.id).first_or_404()
    atual = _decimal(request.form, "valor_atual")
    if atual is None:
        flash("Informe um valor atual válido.", "error")
        return redirect(url_for("planejamento.metas"))

    meta.valor_atual = atual
    db.session.commit()
    flash("Progresso da meta atualizado.", "success")
    return redirect(url_for("planejamento.metas"))


@planejamento_bp.route("/metas/<int:meta_id>/excluir", methods=["POST"])
@login_required
def excluir_meta(meta_id):
    meta = Meta.query.filter_by(id=meta_id, usuario_id=current_user.id).first_or_404()
    db.session.delete(meta)
    db.session.commit()
    flash("Meta excluída.", "info")
    return redirect(url_for("planejamento.metas"))


@planejamento_bp.route("/orcamentos", methods=["GET", "POST"])
@login_required
def orcamentos():
    hoje = date.today()
    ano = request.args.get("ano", type=int) or hoje.year
    mes = request.args.get("mes", type=int) or hoje.month
    if mes < 1 or mes > 12:
        mes = hoje.month

    if request.method == "POST":
        try:
            ano = int(request.form.get("ano", ano))
            mes = int(request.form.get("mes", mes))
            categoria_id = int(request.form.get("categoria_id", 0))
        except (TypeError, ValueError):
            flash("Informe período e categoria válidos.", "error")
            return redirect(url_for("planejamento.orcamentos", ano=ano, mes=mes))
        limite = _decimal(request.form, "valor_limite")
        categoria = Categoria.query.filter_by(
            id=categoria_id, usuario_id=current_user.id, tipo="despesa"
        ).first()

        if categoria is None or limite is None or limite <= 0 or mes < 1 or mes > 12:
            flash("Selecione uma categoria de despesa e informe um limite válido.", "error")
        else:
            orcamento = OrcamentoMensal.query.filter_by(
                usuario_id=current_user.id,
                categoria_id=categoria.id,
                ano=ano,
                mes=mes,
            ).first()
            if orcamento:
                orcamento.valor_limite = limite
            else:
                db.session.add(OrcamentoMensal(
                    usuario_id=current_user.id,
                    categoria_id=categoria.id,
                    ano=ano,
                    mes=mes,
                    valor_limite=limite,
                ))
            db.session.commit()
            flash("Orçamento salvo.", "success")
        return redirect(url_for("planejamento.orcamentos", ano=ano, mes=mes))

    categorias = Categoria.query.filter_by(
        usuario_id=current_user.id, tipo="despesa"
    ).order_by(Categoria.nome).all()
    orcamentos_usuario = OrcamentoMensal.query.filter_by(
        usuario_id=current_user.id, ano=ano, mes=mes
    ).all()

    gastos = {}
    for item in orcamentos_usuario:
        total = db.session.query(db.func.sum(Transacao.valor)).filter(
            Transacao.usuario_id == current_user.id,
            Transacao.tipo == "despesa",
            Transacao.categoria_id == item.categoria_id,
            extract("year", Transacao.data) == ano,
            extract("month", Transacao.data) == mes,
        ).scalar()
        gastos[item.categoria_id] = total or Decimal("0")

    return render_template(
        "orcamentos.html",
        categorias=categorias,
        orcamentos=orcamentos_usuario,
        gastos=gastos,
        ano=ano,
        mes=mes,
    )


@planejamento_bp.route("/orcamentos/<int:orcamento_id>/excluir", methods=["POST"])
@login_required
def excluir_orcamento(orcamento_id):
    orcamento = OrcamentoMensal.query.filter_by(
        id=orcamento_id, usuario_id=current_user.id
    ).first_or_404()
    ano, mes = orcamento.ano, orcamento.mes
    db.session.delete(orcamento)
    db.session.commit()
    flash("Orçamento excluído.", "info")
    return redirect(url_for("planejamento.orcamentos", ano=ano, mes=mes))
