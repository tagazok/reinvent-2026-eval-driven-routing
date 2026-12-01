#!/usr/bin/env bash
# Delete branches that are already merged into main, locally and on `origin` (your fork).
#
#   ./scripts/prune-merged-branches.sh                    # dry run: lists what would be deleted, changes nothing
#   ./scripts/prune-merged-branches.sh --delete           # asks for confirmation, then deletes
#   ./scripts/prune-merged-branches.sh --delete --yes     # no prompt
#   ./scripts/prune-merged-branches.sh --no-fetch         # use the refs you already have (offline)
#   ./scripts/prune-merged-branches.sh --keep talk-prep --keep talk/outline-v7   # protect more branches
#
# Rules:
#   - "Merged" means every commit of the branch is reachable from origin/main (git branch --merged). Branches whose
#     PR was squash-merged or rebased are NOT detected as merged and are left alone. The list is computed at run time.
#   - Only the `origin` remote is touched. `upstream` (the original repository) is never touched.
#   - main, HEAD and the branch you are on are never deleted. Add more with --keep.
#   - Local branches are deleted with `git branch -d`, which refuses anything unmerged.
#   - Deleting a remote branch cannot be undone from here, but the commits stay in main. Restore a branch with
#     `git push origin <sha>:refs/heads/<name>` (the dry run prints each branch's last commit).
set -euo pipefail
CDPATH= cd "$(dirname "$0")/.."

DELETE=0; YES=0; FETCH=1; BASE="main"; KEEP=(main HEAD)
while [ $# -gt 0 ]; do
  case "$1" in
    --delete) DELETE=1 ;;
    --yes|-y) YES=1 ;;
    --no-fetch) FETCH=0 ;;
    --keep) shift; [ $# -gt 0 ] || { echo "--keep needs a branch name" >&2; exit 2; }; KEEP+=("$1") ;;
    -h|--help) sed -n '2,19p' "$0"; exit 0 ;;
    *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
  esac
  shift
done

git remote get-url origin >/dev/null 2>&1 || { echo "No 'origin' remote in this repository." >&2; exit 1; }
if [ "$FETCH" -eq 1 ]; then echo "Fetching origin (with prune)..."; git fetch --prune origin >/dev/null; fi
git rev-parse --verify -q "origin/$BASE" >/dev/null || { echo "origin/$BASE not found." >&2; exit 1; }
KEEP+=("$(git branch --show-current)")

is_kept() { local b="$1" k; for k in "${KEEP[@]}"; do [ "$b" = "$k" ] && return 0; done; return 1; }

REMOTE=(); LOCAL=()
while IFS= read -r ref; do
  b="${ref#origin/}"
  case "$ref" in origin/*) ;; *) continue ;; esac
  is_kept "$b" || REMOTE+=("$b")
done < <(git branch -r --merged "origin/$BASE" --format='%(refname:short)')
while IFS= read -r b; do
  [ -n "$b" ] && ! is_kept "$b" && LOCAL+=("$b")
done < <(git branch --merged "origin/$BASE" --format='%(refname:short)')

show() { local pre="$1"; shift; local b; for b in "$@"; do printf '  %-48s %s\n' "$b" "$(git log -1 --format='%h %cs %s' "$pre$b" | cut -c1-60)"; done; }
echo; echo "Merged into origin/$BASE, remote (origin): ${#REMOTE[@]}"; [ ${#REMOTE[@]} -gt 0 ] && show origin/ "${REMOTE[@]}"
echo; echo "Merged into origin/$BASE, local: ${#LOCAL[@]}";          [ ${#LOCAL[@]}  -gt 0 ] && show ""        "${LOCAL[@]}"
echo; echo "Protected: ${KEEP[*]}"

if [ "$DELETE" -eq 0 ]; then echo; echo "Dry run. Nothing changed. Re-run with --delete to delete."; exit 0; fi
[ $(( ${#REMOTE[@]} + ${#LOCAL[@]} )) -gt 0 ] || { echo "Nothing to delete."; exit 0; }

if [ "$YES" -eq 0 ]; then
  read -r -p "Delete the branches above (remote branches cannot be restored without their commit id)? [y/N] " ans
  [ "$ans" = "y" ] || [ "$ans" = "Y" ] || { echo "Aborted."; exit 1; }
fi

[ ${#REMOTE[@]} -gt 0 ] && git push origin --delete "${REMOTE[@]}"
[ ${#LOCAL[@]}  -gt 0 ] && git branch -d "${LOCAL[@]}"
git fetch --prune origin >/dev/null
echo "Done."
