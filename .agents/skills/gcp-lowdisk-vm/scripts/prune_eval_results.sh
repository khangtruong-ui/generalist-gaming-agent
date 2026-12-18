#!/usr/bin/env bash
# Shrink fetched in-kernel eval results before `git add` (disk + push egress): drop o1/ + __pycache__, keep every 10th screenshot, gzip the server log.
# usage: prune_eval_results.sh results/kernel_eval/sub_014 [more dirs]
set -euo pipefail
for d in "$@"; do
  rm -rf "$d/o1" "$d/__pycache__"
  for g in "$d"/eval/*/shots; do
    [ -d "$g" ] && ls "$g" | awk 'NR%10!=1' | sed "s|^|$g/|" | xargs -r rm -f
  done
  [ -f "$d/serve.log" ] && gzip -f "$d/serve.log"
  du -sh "$d"
done
