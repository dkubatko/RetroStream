#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./.env
cert=$(mktemp)
trap 'rm -f "$cert"' EXIT
./tower-ssh 'docker exec -u 1000 retrostream cat /home/ubuntu/.config/sunshine/web/cert.pem' > "$cert"
for host in tower tower.local "$TOWER_IP"; do
  if curl --noproxy '*' -fs --max-time 4 --cacert "$cert" "https://$host:8790/" >/dev/null; then
    url=$(./tower-ssh 'docker exec -u 1000 retrostream python3 /opt/retro/control.py invite')
    code=${url##*#}
    test "${#code}" = 64
    echo "Opening https://$host:8790/ with Tower's local certificate"
    openssl x509 -in "$cert" -noout -fingerprint -sha256
    open "https://$host:8790/#$code"
    exit
  fi
done
echo "Could not reach the RetroStream pairing page on Tower."
exit 1
