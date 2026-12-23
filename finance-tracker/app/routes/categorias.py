from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app import db
from app.models import Categoria, Transacao

categorias_bp = Blueprint("categorias", __name__, url_prefix="/categorias")

COR_PADRAO = "#3F6C51"


def _cor_valida(cor):
    cor = (cor or "").strip()
    if len(cor) == 7 and cor.startswith("#"):
        try:
            int(cor[1:], 16)
            return cor
        except ValueError:
            return None
    return None


@categorias_bp.route("/", methods=["GET", "POST"])
@login_required
def listar():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        tipo = request.form.get("tipo", "")
        cor = _cor_valida(request.form.get("cor")) or COR_PADRAO

        erro = None
        if not nome:
            erro = "Informe o nome da categoria."
        elif len(nome) > 80:
            erro = "O nome deve ter no máximo 80 caracteres."
        elif tipo not in ("receita", "despesa"):
            erro = "Selecione o tipo (receita ou despesa)."
        elif Categoria.query.filter_by(
            nome=nome, tipo=tipo, usuario_id=current_user.id
        ).first():
            erro = "Já existe uma categoria com este nome e tipo."

        if erro:
            flash(erro, "error")
            return redirect(url_for("categorias.listar"))

        db.session.add(Categoria(nome=nome, tipo=tipo, cor=cor, usuario_id=current_user.id))
        db.session.commit()
        flash("Categoria criada.", "success")
        return redirect(url_for("categorias.listar"))

    categorias = (
        Categoria.query.filter_by(usuario_id=current_user.id)
        .order_by(Categoria.tipo, Categoria.nome)
        .all()
    )
    return render_template("categorias.html", categorias=categorias)


@categorias_bp.route("/<int:categoria_id>/editar", methods=["GET", "POST"])
@login_required
def editar(categoria_id):
    categoria = Categoria.query.filter_by(
        id=categoria_id, usuario_id=current_user.id
    ).first_or_404()

    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        tipo = request.form.get("tipo", categoria.tipo)
        cor = _cor_valida(request.form.get("cor")) or categoria.cor or COR_PADRAO

        erro = None
        if not nome:
            erro = "Informe o nome da categoria."
        elif len(nome) > 80:
            erro = "O nome deve ter no máximo 80 caracteres."
        elif tipo not in ("receita", "despesa"):
            erro = "Selecione o tipo (receita ou despesa)."
        else:
            duplicada = Categoria.query.filter(
                Categoria.nome == nome,
                Categoria.tipo == tipo,
                Categoria.usuario_id == current_user.id,
                Categoria.id != categoria.id,
            ).first()
            if duplicada:
                erro = "Já existe uma categoria com este nome e tipo."
            elif tipo != categoria.tipo and Transacao.query.filter_by(
                categoria_id=categoria.id
            ).first():
                erro = "Não é possível trocar o tipo de uma categoria que já tem transações."

        if erro:
            flash(erro, "error")
            return render_template("form_categoria.html", categoria=categoria, nome=nome, tipo=tipo, cor=cor)

        categoria.nome = nome
        categoria.tipo = tipo
        categoria.cor = cor
        db.session.commit()
        flash("Categoria atualizada.", "success")
        return redirect(url_for("categorias.listar"))

    return render_template(
        "form_categoria.html",
        categoria=categoria,
        nome=categoria.nome,
        tipo=categoria.tipo,
        cor=categoria.cor or COR_PADRAO,
    )


@categorias_bp.route("/<int:categoria_id>/excluir", methods=["POST"])
@login_required
def excluir(categoria_id):
    categoria = Categoria.query.filter_by(
        id=categoria_id, usuario_id=current_user.id
    ).first_or_404()

    em_uso = Transacao.query.filter_by(categoria_id=categoria.id).count()
    if em_uso:
        flash(
            f"Não é possível excluir: {em_uso} transação(ões) usam esta categoria.",
            "error",
        )
        return redirect(url_for("categorias.listar"))

    db.session.delete(categoria)
    db.session.commit()
    flash("Categoria excluída.", "info")
    return redirect(url_for("categorias.listar"))
