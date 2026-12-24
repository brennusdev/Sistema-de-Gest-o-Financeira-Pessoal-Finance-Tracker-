"""Entrypoint da Vercel (Python runtime / WSGI).

A Vercel detecta este arquivo (nome reconhecido, na raiz do Root Directory
`finance-tracker`) e carrega a variável de módulo `app`. Gunicorn/Docker não
são usados na Vercel.
"""

from app import create_app

app = create_app()
