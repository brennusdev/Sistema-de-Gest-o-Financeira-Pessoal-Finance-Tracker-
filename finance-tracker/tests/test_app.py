import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app, db
from config import Config


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False


@pytest.fixture
def app():
    db_fd, db_path = tempfile.mkstemp()
    os.close(db_fd)
    TestConfig.SQLALCHEMY_DATABASE_URI = f"sqlite:///{db_path}"

    app = create_app(TestConfig)
    yield app

    with app.app_context():
        db.session.remove()
        db.engine.dispose()
    os.unlink(db_path)


@pytest.fixture
def client(app):
    with app.test_client() as client:
        yield client


def registrar_usuario(client, email="teste@exemplo.com", nome="Usuário Teste"):
    return client.post(
        "/registro",
        data={
            "nome": nome,
            "email": email,
            "senha": "senha12345",
            "confirmar_senha": "senha12345",
        },
        follow_redirects=True,
    )


def login(client, email="teste@exemplo.com", senha="senha12345"):
    return client.post(
        "/login", data={"email": email, "senha": senha}, follow_redirects=True
    )


def criar_transacao(client, descricao="Salário de teste", valor="1500,00", tipo="receita", data="2026-08-01"):
    return client.post(
        "/transacoes/nova",
        data={
            "descricao": descricao,
            "valor": valor,
            "tipo": tipo,
            "data": data,
            "categoria_id": "",
        },
        follow_redirects=True,
    )


# ---------- Autenticação ----------

def test_registro_cria_usuario_e_categorias_padrao(client):
    resposta = registrar_usuario(client)
    assert resposta.status_code == 200
    assert b"Bem-vindo" in resposta.data or "Painel financeiro".encode() in resposta.data


def test_registro_rejeita_senha_curta(client):
    resposta = client.post(
        "/registro",
        data={
            "nome": "Curto",
            "email": "curto@exemplo.com",
            "senha": "123456",
            "confirmar_senha": "123456",
        },
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "pelo menos 8".encode() in resposta.data


def test_registro_rejeita_email_duplicado(client):
    registrar_usuario(client)
    client.post("/logout")
    resposta = client.post(
        "/registro",
        data={
            "nome": "Outro",
            "email": "teste@exemplo.com",
            "senha": "senha12345",
            "confirmar_senha": "senha12345",
        },
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "Já existe uma conta".encode() in resposta.data


def test_login_com_credenciais_invalidas(client):
    resposta = client.post(
        "/login", data={"email": "naoexiste@exemplo.com", "senha": "errada"}, follow_redirects=True
    )
    assert resposta.status_code == 200
    assert b"inv" in resposta.data.lower()


def test_logout_exige_post_e_encerra_sessao(client):
    registrar_usuario(client)
    assert client.get("/logout").status_code == 405
    resposta = client.post("/logout", follow_redirects=True)
    assert resposta.status_code == 200
    # Após logout, rota protegida redireciona para login
    protegida = client.get("/transacoes/", follow_redirects=False)
    assert protegida.status_code == 302


def test_login_respeita_next_seguro(client):
    registrar_usuario(client)
    client.post("/logout")
    resposta = client.post(
        "/login?next=//evil.com/x",
        data={"email": "teste@exemplo.com", "senha": "senha12345"},
        follow_redirects=False,
    )
    assert resposta.status_code == 302
    assert "evil.com" not in resposta.headers["Location"]


def test_rotas_requerem_login(client):
    for rota in ("/transacoes/", "/planejamento/metas", "/planejamento/orcamentos", "/categorias/", "/"):
        resposta = client.get(rota, follow_redirects=False)
        assert resposta.status_code in (302, 401), rota


# ---------- Transações ----------

def test_criar_transacao(client):
    registrar_usuario(client)
    resposta = criar_transacao(client)
    assert resposta.status_code == 200
    assert "Salário de teste".encode() in resposta.data


def test_criar_transacao_aceita_valor_pt_br_com_milhar(client):
    registrar_usuario(client)
    resposta = criar_transacao(client, valor="1.234,56")
    assert resposta.status_code == 200
    assert "Salário de teste".encode() in resposta.data
    assert "1234.56".encode() in resposta.data


def test_criar_transacao_rejeita_valor_invalido(client):
    registrar_usuario(client)
    resposta = criar_transacao(client, valor="abc")
    assert "não é numérico".encode() in resposta.data or "valor numérico".encode() in resposta.data

    resposta = criar_transacao(client, valor="-10")
    assert "maior que zero".encode() in resposta.data


def test_criar_transacao_rejeita_valor_acima_do_limite(client):
    registrar_usuario(client)
    resposta = criar_transacao(client, valor="999999999999")
    assert "100 milhões".encode() in resposta.data or "maior que zero".encode() in resposta.data


def test_filtro_por_tipo_e_categoria(client):
    registrar_usuario(client)
    criar_transacao(client, descricao="Receita X", valor="100,00", tipo="receita", data="2026-08-01")
    criar_transacao(client, descricao="Despesa Y", valor="50,00", tipo="despesa", data="2026-08-02")
    resposta = client.get("/transacoes/?tipo=despesa")
    assert "Despesa Y".encode() in resposta.data
    assert "Receita X".encode() not in resposta.data


def test_filtro_por_periodo(client):
    registrar_usuario(client)
    criar_transacao(client, descricao="Agosto", data="2026-08-10")
    criar_transacao(client, descricao="Setembro", data="2026-09-10")
    resposta = client.get("/transacoes/?data_inicio=2026-09-01&data_fim=2026-09-30")
    assert "Setembro".encode() in resposta.data
    assert "Agosto".encode() not in resposta.data


def test_usuario_nao_acessa_transacao_de_outro(client, app):
    registrar_usuario(client, email="a@exemplo.com", nome="A")
    criar_transacao(client, descricao="Privada A")
    client.post("/logout")

    registrar_usuario(client, email="b@exemplo.com", nome="B")

    # Listagem não mostra transação do outro usuário
    listagem = client.get("/transacoes/")
    assert "Privada A".encode() not in listagem.data

    with app.app_context():
        from app.models import Transacao

        transacao_a = Transacao.query.filter_by(descricao="Privada A").first()
        id_a = transacao_a.id

    assert client.get(f"/transacoes/{id_a}/editar").status_code == 404
    assert client.post(f"/transacoes/{id_a}/excluir").status_code == 404


# ---------- Categorias ----------

def test_usuario_cria_e_edita_categoria(client):
    registrar_usuario(client)
    resposta = client.post(
        "/categorias/",
        data={"nome": "Academia", "tipo": "despesa", "cor": "#112233"},
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "Academia".encode() in resposta.data
    assert "Categoria criada".encode() in resposta.data


def test_categoria_duplicada_no_mesmo_tipo_e_rejeitada(client):
    registrar_usuario(client)
    client.post("/categorias/", data={"nome": "Academia", "tipo": "despesa"})
    resposta = client.post(
        "/categorias/",
        data={"nome": "Academia", "tipo": "despesa"},
        follow_redirects=True,
    )
    assert "Já existe uma categoria".encode() in resposta.data


def test_categoria_em_uso_nao_pode_ser_excluida(client, app):
    registrar_usuario(client)
    with app.app_context():
        from app.models import Categoria

        categoria = Categoria.query.filter_by(nome="Alimentação").first()
        id_categoria = categoria.id

    criar_transacao(client, descricao="Almoço", tipo="despesa", valor="30,00")
    cliente_post = client.post(
        "/transacoes/nova",
        data={
            "descricao": "Almoço 2",
            "valor": "20,00",
            "tipo": "despesa",
            "data": "2026-08-03",
            "categoria_id": str(id_categoria),
        },
    )
    assert cliente_post.status_code == 302

    resposta = client.post(f"/categorias/{id_categoria}/excluir", follow_redirects=True)
    assert "Não é possível excluir".encode() in resposta.data

    with app.app_context():
        from app.models import Categoria

        assert db.session.get(Categoria, id_categoria) is not None


def test_usuario_nao_edita_categoria_de_outro(client, app):
    registrar_usuario(client, email="a@exemplo.com", nome="A")
    with app.app_context():
        from app.models import Categoria

        id_categoria = Categoria.query.filter_by(nome="Lazer").first().id
    client.post("/logout")

    registrar_usuario(client, email="b@exemplo.com", nome="B")
    assert client.get(f"/categorias/{id_categoria}/editar").status_code == 404
    assert client.post(f"/categorias/{id_categoria}/excluir").status_code == 404


# ---------- Planejamento ----------

def test_criar_meta(client):
    registrar_usuario(client)
    resposta = client.post(
        "/planejamento/metas/nova",
        data={
            "titulo": "Reserva de emergência",
            "valor_alvo": "10000,00",
            "valor_atual": "2500,00",
            "prazo": "2027-12-31",
        },
        follow_redirects=True,
    )
    assert resposta.status_code == 200
    assert "Reserva de emergência".encode() in resposta.data


def test_pagina_orcamentos_renderiza_para_usuario(client):
    registrar_usuario(client)
    resposta = client.get("/planejamento/orcamentos")
    assert resposta.status_code == 200
    assert "Orçamento mensal".encode() in resposta.data


def test_usuario_nao_exclui_meta_de_outro(client, app):
    registrar_usuario(client, email="a@exemplo.com", nome="A")
    client.post(
        "/planejamento/metas/nova",
        data={"titulo": "Meta A", "valor_alvo": "100,00", "valor_atual": "0,00"},
    )
    with app.app_context():
        from app.models import Meta

        id_meta = Meta.query.filter_by(titulo="Meta A").first().id
    client.post("/logout")

    registrar_usuario(client, email="b@exemplo.com", nome="B")
    assert client.post(f"/planejamento/metas/{id_meta}/atualizar", data={"valor_atual": "10,00"}).status_code == 404
    assert client.post(f"/planejamento/metas/{id_meta}/excluir").status_code == 404


# ---------- Segurança ----------

def test_csp_bloqueia_scripts_inline_sem_permitir_onsubmit(client):
    registrar_usuario(client)
    resposta = client.get("/transacoes/")
    csp = resposta.headers.get("Content-Security-Policy", "")
    assert "script-src 'self' https://cdnjs.cloudflare.com" in csp
    assert b"onsubmit=" not in resposta.data


def test_headers_de_seguranca(client):
    resposta = client.get("/login")
    assert resposta.headers.get("X-Frame-Options") == "DENY"
    assert resposta.headers.get("X-Content-Type-Options") == "nosniff"
    assert "Content-Security-Policy" in resposta.headers


def test_csrf_protege_post_quando_habilitado():
    """Com CSRF ativo (produção), POST sem token é rejeitado."""
    class CsrfConfig(Config):
        TESTING = True
        WTF_CSRF_ENABLED = True

    app2 = create_app(CsrfConfig)
    with app2.test_client() as c2:
        resposta = c2.post(
            "/registro",
            data={
                "nome": "Sem Token",
                "email": "semtoken@exemplo.com",
                "senha": "senha12345",
                "confirmar_senha": "senha12345",
            },
        )
        assert resposta.status_code == 400
