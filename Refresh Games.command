#!/bin/sh
set -eu
cd "$(dirname "$0")"
./tower-ssh 'docker exec -u 1000 retrostream python3 -c "import library; print(library.scan())"'
