#!/bin/sh
# Roda um coletor e avisa o Uptime Kuma (monitor push) do resultado.
#
# Uso: rodar-coletor <cldf|dodf|transparencia|exportar>          coleta (ou exporta)
#      rodar-coletor --folga <cldf|dodf|transparencia|exportar>  só avisa o Kuma (fim de semana)
#
# "exportar" gera os JSON do site e publica no repositório de dados (publicar-dados).
#
# O --folga mantém o monitor push com prazo de ~1 dia mesmo sem coleta no fim de
# semana; sem ele, uma falha na segunda só seria notada depois de 3 dias.
#
# O token do monitor vem de /run/secrets/kuma_push_<coletor> (só o token, sem a URL).
# O aviso vai para http://uptime-kuma:3001 pela rede Docker "agora".
set -u

folga=false
if [ "${1:-}" = "--folga" ]; then
  folga=true
  shift
fi
nome=${1:-}
case $nome in
  cldf) comando="python /app/scrapers/coletor_cldf_v2.py" ;;
  dodf) comando="python /app/scrapers/sinj_dodf.py" ;;
  transparencia) comando="python /app/scrapers/coletor_transparencia.py" ;;
  exportar) comando=publicar-dados ;;
  *)
    echo "uso: rodar-coletor [--folga] <cldf|dodf|transparencia|exportar>" >&2
    exit 2
    ;;
esac

if [ "$folga" = true ]; then
  rc=0
  mensagem="fim de semana, sem coleta"
else
  inicio=$(date +%s)
  # shellcheck disable=SC2086  # comando de 1 ou 2 palavras fixas, definido acima
  $comando
  rc=$?
  duracao=$(($(date +%s) - inicio))
  if [ "$rc" -eq 0 ]; then
    mensagem="ok em ${duracao}s"
  else
    mensagem="falhou (saída $rc) depois de ${duracao}s; veja docker logs agora-coletores"
  fi
fi

token_file="/run/secrets/kuma_push_$nome"
if [ -r "$token_file" ]; then
  status=up
  [ "$rc" -eq 0 ] || status=down
  python - "$token_file" "$status" "$mensagem" <<'EOF' || echo "aviso: não consegui avisar o Uptime Kuma" >&2
import re, sys, urllib.parse, urllib.request
token = open(sys.argv[1], encoding="utf-8").read().strip()
if not re.fullmatch(r"[A-Za-z0-9]{8,64}", token):
    sys.exit("token do Kuma fora do formato esperado")
query = urllib.parse.urlencode({"status": sys.argv[2], "msg": sys.argv[3], "ping": ""})
urllib.request.urlopen(f"http://uptime-kuma:3001/api/push/{token}?{query}", timeout=15).read()
EOF
else
  echo "aviso: $token_file não existe; Uptime Kuma não foi avisado" >&2
fi
exit "$rc"
