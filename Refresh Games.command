#!/bin/sh
set -eu
cd "$(dirname "$0")"
./tower-ssh 'docker restart -t 10 retrostream'
echo 'Open RetroStream again in Moonlight to see your games.'
