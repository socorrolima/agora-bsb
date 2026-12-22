#!/bin/sh
# Exporta os dados públicos do banco (papel agora_reader, só leitura) para JSON e
# publica no repositório de dados (AGORA_DADOS_REPO), que o site lê.
#
# A chave SSH (/run/secrets/deploy_key_dados) é uma deploy key com escrita só nesse
# repositório. A chave do GitHub é conferida contra uma lista fixa (sem "aceitar a
# primeira que aparecer"). Tudo acontece numa pasta temporária, apagada no fim.
set -eu

repo=${AGORA_DADOS_REPO:?defina AGORA_DADOS_REPO (git@github.com:<dono>/<repo>.git)}
known_hosts=/etc/ssh/github_known_hosts

trabalho=$(mktemp -d /tmp/publicar.XXXXXX)
trap 'rm -rf "$trabalho"' EXIT
export HOME="$trabalho"

# O ssh recusa chave legível por outros; a do secret vem 644 (ver o compose).
cp /run/secrets/deploy_key_dados "$trabalho/chave"
chmod 600 "$trabalho/chave"
export GIT_SSH_COMMAND="ssh -F /dev/null -i $trabalho/chave -o IdentitiesOnly=yes \
-o StrictHostKeyChecking=yes -o UserKnownHostsFile=$known_hosts -o BatchMode=yes \
-o ConnectTimeout=20"
export GIT_TERMINAL_PROMPT=0

if ! git clone --quiet --depth 1 "$repo" "$trabalho/repo" 2>"$trabalho/clone.log"; then
  cat "$trabalho/clone.log" >&2
  echo "erro: não consegui clonar $repo" >&2
  exit 1
fi
cd "$trabalho/repo"
git rev-parse --verify --quiet HEAD >/dev/null || git checkout --quiet -b main

PGUSER=agora_reader \
AGORA_DB_PASSWORD_FILE=/run/secrets/agora_reader_password \
AGORA_EXPORT_DIR="$trabalho/repo" \
  python /app/scrapers/exportar.py

git add proposicoes.json dodf.json status.json
if git diff --cached --quiet -- proposicoes.json dodf.json && git rev-parse --verify --quiet HEAD >/dev/null; then
  # Dados iguais aos publicados: não cria commit só por causa do horário em status.json.
  echo "dados sem mudança; nada publicado"
  exit 0
fi
git -c user.name="Ágora BsB (homelab)" -c user.email="agora-exportador@homelab.invalid" \
  commit --quiet -m "Dados de $(date '+%d/%m/%Y %H:%M')"
git push --quiet origin HEAD:main
echo "publicado: $(git rev-parse --short HEAD)"
