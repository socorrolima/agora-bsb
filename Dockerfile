# syntax=docker/dockerfile:1
# Imagem dos coletores do Ágora BsB (roda no homelab, stack agora-coletores).
# Build:  docker build -t agora-coletores:$(git rev-parse --short HEAD) .
# Os testes rodam durante o build: se falharem, a imagem não é gerada.

FROM python:3.13.18-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
# tzdata: o DODF usa a data local (America/Sao_Paulo) e o agendador também.
# git + openssh-client: publicar-dados envia os JSON ao repositório de dados.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata git openssh-client \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY scrapers/ scrapers/

FROM base AS teste
COPY tests/ tests/
RUN pip install pytest==9.2.0 && python -m pytest -q tests && touch /tmp/testes-ok

FROM base
# Força a etapa de testes (sem esta linha o BuildKit pularia a etapa "teste").
COPY --from=teste /tmp/testes-ok /tmp/testes-ok
# Agendador (cron para contêiner), versão fixa e conferida pelo sha256.
ADD --chmod=755 \
    --checksum=sha256:e618162b8c48b42027460defcfebf68349011c99c65e263a9965623a035be48f \
    https://github.com/aptible/supercronic/releases/download/v0.2.52/supercronic-linux-amd64 \
    /usr/local/bin/supercronic
COPY --chmod=755 docker/rodar-coletor.sh /usr/local/bin/rodar-coletor
COPY --chmod=755 docker/publicar-dados.sh /usr/local/bin/publicar-dados
# Chaves SSH do GitHub (de https://api.github.com/meta), conferidas a cada push.
COPY --chmod=644 docker/github_known_hosts /etc/ssh/github_known_hosts
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin coletor
USER coletor
# O crontab vem do stack (horários são configuração do servidor, não do código).
CMD ["supercronic", "/etc/agora/crontab"]
