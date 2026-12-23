#!/usr/bin/env bash
# step.sh part <i>            render one piece, seal it (encrypted) into /tmp/sealed
# step.sh film <part result>  open all pieces, make the film, publish it in the private repo
set -uo pipefail
what=$1; arg=$2; id=$(cat RUN); mkdir -p /tmp/sealed /tmp/in /tmp/out /tmp/logs
export KEY=$(printf '%s' "$TOKEN|pieces" | sha256sum | cut -d' ' -f1)
seal() { tar -C "$1" -cf - . | openssl enc -aes-256-cbc -pbkdf2 -pass env:KEY -out "$2"; }
open_() { openssl enc -d -aes-256-cbc -pbkdf2 -pass env:KEY -in "$1" | tar -C "$2" -xf -; }
bash ci/fetch.sh "$id" "$what" || exit 1
tok=$TOKEN; unset TOKEN
if [ "$what" = part ]; then
  (cd /tmp/src && OUT=/tmp/out bash /tmp/job/part.sh "$arg") > "/tmp/logs/part$arg.log" 2>&1; rc=$?
  seal /tmp/logs "/tmp/sealed/log$arg.bin"
  [ $rc = 0 ] && [ -n "$(ls -A /tmp/out)" ] || { echo "::error::piece failed (log is in the private repo's release)"; exit 1; }
  seal /tmp/out "/tmp/sealed/out$arg.bin" || exit 1
  echo "piece ok"; exit 0
fi
shopt -s nullglob
for f in /tmp/got/log*.bin; do open_ "$f" /tmp/logs; done
rc=1
if [ "$arg" = success ]; then
  rc=0; for f in /tmp/got/out*.bin; do open_ "$f" /tmp/in || rc=1; rm -f "$f"; done
  [ $rc = 0 ] && { (cd /tmp/src && IN=/tmp/in OUT=/tmp/out bash /tmp/job/film.sh) > /tmp/logs/film.log 2>&1; rc=$?; }
  [ -n "$(ls -A /tmp/out)" ] || rc=1
fi
tar -C /tmp/logs -czf /tmp/logs.tgz .
export GH_TOKEN=$tok; tag="$id-$(date -u +%m%d-%H%M)"
if [ $rc = 0 ]; then
  for i in 1 2 3; do gh release create "$tag" /tmp/out/* /tmp/logs.tgz -R "$SRC" --prerelease --title "$id" --notes "Rendered by the public runner." >/dev/null 2>&1 && { echo "film is in the private repo"; exit 0; }; gh release delete "$tag" -R "$SRC" -y --cleanup-tag >/dev/null 2>&1; sleep 20; done
  echo "::error::could not publish the film"; exit 1
fi
gh release create "failed-$tag" /tmp/logs.tgz -R "$SRC" --prerelease --title "failed: $id" --notes "Logs of the failed run." >/dev/null 2>&1
echo "::error::render failed, logs are in the private repo"; exit 1
