#!/usr/bin/env bash
# Uploads the committed working bot (bots/ourbot at HEAD) to the ladder under <name>, then
# tags HEAD <name> and pushes the tag, so the ladder name and the git tag are the same thing.
#
#   tools/submit.sh <name> ["what changed"]
#
# Refuses before uploading when: <name> is not a valid tag name or the tag already exists;
# bots/ourbot has uncommitted or untracked changes. What is uploaded is an unpacked copy of
# HEAD (tools/getbot.sh), so the zip always equals the tagged commit. No tag is made if the
# upload fails. If only the push fails, the tag stays local: git push origin refs/tags/<name>.
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || $1 == -h || $1 == --help ]]; then
    sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
fi

cd "$(git rev-parse --show-toplevel)"
name=$1
desc=${2:-}

git check-ref-format "refs/tags/$name" || { echo "submit: '$name' is not a valid tag name" >&2; exit 1; }
if git rev-parse -q --verify "refs/tags/$name" >/dev/null; then
    echo "submit: tag $name already exists; pick a new name" >&2
    exit 1
fi
if [[ -n $(git status --porcelain -- bots/ourbot) ]]; then
    echo "submit: bots/ourbot has uncommitted changes; commit them first:" >&2
    git status --short -- bots/ourbot >&2
    exit 1
fi

copy=lab/submit/$name
tools/getbot.sh HEAD "$copy"
args=(-n "$name")
[[ -n $desc ]] && args+=(-d "$desc")
log=lab/submit/$name.log
unswbc submit "${args[@]}" "$copy" | tee "$log"

git tag -a "$name" HEAD -m "$name: ladder submission (uploaded $(date -u +%Y-%m-%dT%H:%MZ)).${desc:+ $desc}
$(grep '^submitted' "$log" || true)

path: bots/ourbot"
echo "tagged $name -> $(git rev-parse --short HEAD)"
git push origin "refs/tags/$name" || echo "submit: push failed; tag $name is local only" >&2
