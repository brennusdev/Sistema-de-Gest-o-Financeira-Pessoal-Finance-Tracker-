# Finance Tracker

Sistema de gestão financeira pessoal: registre receitas e despesas, acompanhe
saldo por categoria e visualize a evolução mensal em gráficos.

## Stack

- **Back-end:** Python + Flask, Flask-SQLAlchemy, Flask-Login, Flask-Migrate, Flask-WTF (CSRF), Flask-Limiter, ProxyFix
- **Banco de dados:** SQLite (padrão) — pronto para trocar por PostgreSQL via `DATABASE_URL`
- **Front-end:** HTML + CSS (identidade visual "livro-caixa") + Chart.js (CSP estrita, sem scripts inline)
- **Testes:** pytest

## Funcionalidades

- Cadastro e login de usuários (senha com hash, mínimo de 8 caracteres, sessão via Flask-Login)
- Categorias padrão criadas automaticamente no primeiro acesso e gerenciamento de categorias pelo usuário (criar, editar cor/tipo, excluir)
- CRUD completo de transações (criar, listar, editar, excluir)
- Filtros por tipo, categoria e período
- Valores monetários aceitam formato pt-BR (`1.234,56`)
- Dashboard com saldo do mês, saldo acumulado e últimos lançamentos
- Gráfico de pizza (gastos por categoria) e gráfico de barras (evolução dos últimos 6 meses)
- Metas de economia e orçamentos mensais por categoria
- Rate limit de login (5/min), CSRF, CSP e cabeçalhos de segurança
- Endpoint `GET /health` para health check

## Como rodar localmente

```bash
# 1. Criar e ativar ambiente virtual
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. Instalar dependências
pip install -r requirements.txt

# 3. Rodar a aplicação
python run.py
```

Acesse **http://localhost:5000** — o banco SQLite (`finance.db`) é criado
automaticamente na primeira execução.

## Rodando os testes

```bash
pytest
```

## Estrutura do projeto

```
finance-tracker/
├── app/
│   ├── __init__.py        # Application factory, blueprints, /health, security headers
│   ├── models.py          # Usuario, Categoria, Transacao, Meta, OrcamentoMensal
│   ├── utils.py           # Parsing de data/moeda e validação compartilhados
│   ├── routes/
│   │   ├── auth.py        # Registro, login, logout
│   │   ├── transacoes.py  # CRUD de transações + filtros
│   │   ├── dashboard.py   # Resumo financeiro + endpoints JSON p/ gráficos
│   │   ├── planejamento.py # Metas e orçamentos mensais
│   │   └── categorias.py  # Gerenciamento de categorias pelo usuário
│   ├── templates/
│   └── static/
│       ├── css/style.css
│       └── js/charts.js, app.js
├── migrations/            # Alembic
├── tests/
├── config.py
├── requirements.txt
└── run.py
```

## Migração (dev vs. produção)

- Fora de produção (`FLASK_ENV` diferente de `production`), as tabelas são criadas automaticamente
  com `db.create_all()` na inicialização — conveniência para desenvolvimento.
- Em produção (`FLASK_ENV=production`), o app **não** cria tabelas: as migrações devem ser
  aplicadas antes de subir (`python -m flask --app run.py db upgrade`), como já é feito no
  `Dockerfile` e no `Procfile`.
- Se você alterar o schema, gere uma migração com `python -m flask --app run.py db migrate -m "descrição"`.

## Variáveis de ambiente

| Variável        | Descrição                              | Padrão                    |
|-----------------|------------------------------------------|---------------------------|
| `SECRET_KEY`    | Chave secreta do Flask (sessões/cookies) | chave de desenvolvimento  |
| `DATABASE_URL`  | URI de conexão com o banco               | SQLite local               |
| `COOKIE_SECURE` | Envia cookies só por HTTPS (`true` em produção) | `false` |
| `RATELIMIT_STORAGE_URL` | Backend do rate limit (`redis://...` em produção) | `memory://` |

Em produção, defina `SECRET_KEY` com um valor aleatório forte e `DATABASE_URL`
apontando para um banco PostgreSQL (ex: fornecido pelo Render ou Railway).

Consulte `.env.example`. Em HTTPS, defina `COOKIE_SECURE=true`.

## Deploy

O projeto inclui `Dockerfile` e `Procfile`. Os processos de deploy devem executar
migrações antes de iniciar a aplicação:

```bash
python -m flask --app run.py db upgrade
gunicorn --bind 0.0.0.0:$PORT --workers 2 --timeout 120 run:app
```

Exemplo de variáveis obrigatórias em produção:

```text
FLASK_ENV=production
SECRET_KEY=<chave forte e aleatória>
DATABASE_URL=postgresql://usuario:senha@host:5432/finance
COOKIE_SECURE=true
```

O endpoint `GET /health` pode ser usado como health check.

## Blueprint Render

O arquivo `render.yaml` na raiz do repositório cria, todos na região `oregon` e em
planos pagos prontos para dados reais:

- **Web Service Docker** (`0.5c-512mb`): não hiberna; `preDeployCommand` roda
  `flask db upgrade` antes de cada deploy; `autoDeployTrigger: checksPass` só
  publica após o CI passar.
- **PostgreSQL** (`0.5c-1g`, 10 GB, sem acesso externo): planos pagos incluem
  backups contínuos (PITR) e exports lógicos. O plano free expira em 30 dias e
  não tem backup.
- **Key Value/Redis** (`256mb`, persistência em disco, sem acesso externo):
  usado como `RATELIMIT_STORAGE_URL` via URL interna.

No Render:

1. Conecte o repositório GitHub e aplique o Blueprint.
2. Confirme região e planos (valores em https://render.com/pricing).
3. O HTTPS do domínio `*.onrender.com` é automático; cadastre um domínio próprio
   depois e aguarde o certificado ficar ativo.
4. `COOKIE_SECURE=true` já vem definido — use somente com HTTPS ativo.
5. Configure alertas (Notification Settings) para falhas de deploy, health check,
   erros 5xx e uso de recursos.
6. Teste a restauração: no Dashboard do Postgres → **Recovery**, crie um export
   lógico e restaure em um banco vazio (ou use PITR). Retenção: PITR 3 dias
   (workspace Hobby) / 7 dias (Pro+); exports por 7 dias.

Limitações do Blueprint (feitas no painel após aplicar): domínio próprio/DNS,
notificação/alertas e o teste de restauração de backup.

## Próximos passos sugeridos

- Transações recorrentes (assinaturas, contas fixas)
- Exportação de relatórios em PDF/CSV e importação de extrato bancário
- Armazenamento de rate limit em Redis em produção (`RATELIMIT_STORAGE_URL`)
- Recuperação de senha e verificação de e-mail
- Deploy em Render/Railway com PostgreSQL e rotina de backup
- Alertas por e-mail quando orçamentos forem excedidos
