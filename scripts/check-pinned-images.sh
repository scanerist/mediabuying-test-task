#!/bin/sh
set -eu

fail=0

stages=$(awk 'tolower($1)=="from" && tolower($(NF-1))=="as" {print $NF}' Dockerfile)
refs=$(
  awk 'tolower($1)=="from" {print $2}' Dockerfile
  grep -oE -- '--from=[^ ]+' Dockerfile | cut -d= -f2
)
for ref in $refs; do
  if echo "$stages" | grep -qx "$ref"; then
    continue
  fi
  case "$ref" in
    *@sha256:*) ;;
    *) echo "Dockerfile: образ без digest: $ref" >&2; fail=1 ;;
  esac
done

images=$(awk '$1=="image:" {print $2}; $1=="x-app-image:" {print $3}' docker-compose.yml)
for img in $images; do
  case "$img" in
    *@sha256:*) ;;
    '*app-image'|event-processor:*) ;;
    *) echo "docker-compose.yml: образ без digest: $img" >&2; fail=1 ;;
  esac
done

if [ "$fail" -eq 0 ]; then
  echo "все внешние образы закреплены digest'ами"
fi
exit "$fail"
