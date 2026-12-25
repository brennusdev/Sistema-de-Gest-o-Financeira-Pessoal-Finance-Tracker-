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
├── index.py               # Entrypoint da Vercel (WSGI)
├── vercel.json            # Config da Function Python
├── requirements.txt
└── run.py                 # Execução local
```

## Migração (dev vs. produção)

- Fora de produção (`FLASK_ENV` diferente de `production`), as tabelas são criadas automaticamente
  com `db.create_all()` na inicialização — conveniência para desenvolvimento.
- Em produção (`FLASK_ENV=production`), o app **não** cria tabelas: as migrações devem ser
  aplicadas antes de subir (`python -m flask --app run.py db upgrade`), como no
  `Procfile` (Render) e manualmente na Vercel.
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

## Deploy na Vercel

O projeto roda na Vercel como uma **Vercel Function Python** (runtime WSGI, sem
Gunicorn/Docker). A Vercel detecta o Flask automaticamente e carrega `app` de
`finance-tracker/index.py`.

### Arquivos de deploy

| Arquivo | Papel |
|---|---|
| `index.py` | Entrypoint da Vercel: `app = create_app()` |
| `vercel.json` | `maxDuration` e `excludeFiles` (testes, migrações, caches) |
| `.python-version` | Python 3.12 (versão usada pela Vercel e pelo CI) |

No projeto Vercel, configure **Root Directory = `finance-tracker`** (o
`requirements.txt` e o `index.py` estão nessa pasta).

### Banco de dados: Neon (Vercel Marketplace)

1. No painel do projeto Vercel: **Storage → Create Database → Neon** (Postgres).
2. A integração injeta `DATABASE_URL` (pooled, PgBouncer) e
   `DATABASE_URL_UNPOOLED` (direta) em Production e Preview.
3. A aplicação usa `DATABASE_URL` (pooled); as migrações usam
   `DATABASE_URL_UNPOOLED` (config `MIGRATION_DATABASE_URI`), evitando
   restrições de DDL/prepared statements do pooler.
4. Em serverless (`VERCEL=1`), o app usa `pool_pre_ping`, `pool_recycle=300`,
   `pool_size=1` e `max_overflow=4` para não estourar conexões do Postgres.

### Rate limit: Upstash Redis (Vercel Marketplace)

1. **Storage → Create Database → Upstash** (Redis) e conecte ao projeto.
2. Defina `RATELIMIT_STORAGE_URL` com a URL `rediss://...` fornecida (use a
   variável de ambiente exposta pela integração, ou crie manualmente).
3. Sem Redis, `memory://` funciona apenas para uma instância e perde contadores
   a cada cold start — o app emite aviso em log.

### Variáveis de ambiente (Vercel → Settings → Environment Variables)

```text
FLASK_ENV=production
APP_ENV=production
SECRET_KEY=<chave forte e aleatória>
# DATABASE_URL / DATABASE_URL_UNPOOLED: injetadas pela integração Neon
COOKIE_SECURE=true
RATELIMIT_STORAGE_URL=<url rediss:// do Upstash>
```

O `SECRET_KEY` deve ser gerado, por exemplo, com
`python -c "import secrets; print(secrets.token_urlsafe(48))"`.

### Migrações

Não há etapa de build na Vercel para migrações (o build de uma Function Python
não garante acesso ao banco). Rode as migrações **antes do primeiro deploy** e a
cada mudança de schema, localmente ou no GitHub Actions, apontando
`DATABASE_URL_UNPOOLED` para o banco de produção/preview:

```bash
cd finance-tracker
python -m flask --app run.py db upgrade
```

Atalho no Windows (lê `DATABASE_URL_UNPOOLED` do ambiente ou recebe como parâmetro):

```powershell
# copie a Direct connection string do Neon (Vercel -> Storage -> Neon)
.\scripts\db_upgrade.ps1 -DatabaseUrlUnpooled "postgresql://usuario:senha@host.region.aws.neon.tech/finance?sslmode=require"
```

O script aplica as migrações, mostra a revisão atual e lista as tabelas criadas.

O endpoint `GET /health` (que também testa a conexão com o banco) pode ser usado
para monitoramento externo.

### Primeiro deploy

1. Push do código para o GitHub (o workflow `.github/workflows/ci.yml` roda os
   testes e valida as migrações).
2. No Vercel: **Add New → Project → Import** o repositório, **Root Directory =
   `finance-tracker`**, Framework = Flask (detectado automaticamente).
3. Conecte Neon e Upstash em **Storage** e cadastre as variáveis acima.
4. Rode as migrações contra o banco Neon (`DATABASE_URL_UNPOOLED`).
5. Faça o deploy e valide `/health`, cadastro, login/logout e cookies por HTTPS.
6. Domínio próprio: **Settings → Domains** (o `*.vercel.app` já tem HTTPS
   automático).

### Observações da Vercel

- Limites do Hobby: até 500 MB de bundle Python descompactado, 300 s de duração
  máxima por função e 4,5 MB de corpo de requisição (20 MiB em beta no Python).
- Os arquivos estáticos são servidos pelo Flask (`/static/...`) dentro da função;
  para CDN, mova os assets para `public/` na raiz do projeto Vercel.
- `run.py`, `Dockerfile`, `Procfile` e `render.yaml` continuam no repositório
  para execução local/local em container, mas **não são usados pela Vercel**.
- Logs/observabilidade: **Observability → Vercel Functions** e **Logs**.

## Próximos passos sugeridos

- Transações recorrentes (assinaturas, contas fixas)
- Exportação de relatórios em PDF/CSV e importação de extrato bancário
- Recuperação de senha e verificação de e-mail
- Alertas por e-mail quando orçamentos forem excedidos
- Backup/exportação periódica do Neon (a integração Vercel/Neon fornece
  branches/PITR conforme o plano do Neon; confirme o plano escolhido)
