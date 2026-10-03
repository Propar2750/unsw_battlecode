#!/usr/bin/env bash
# Unpacks our bot as it was at a tag, branch or commit into a folder the arena can play.
#
#   tools/getbot.sh <ref> [dest]        dest defaults to lab/opp/<ref> ('/' becomes '-')
#
#   tools/getbot.sh botv7               -> lab/opp/botv7          (frozen version tag)
#   tools/getbot.sh feat/x              -> lab/opp/feat-x         (tip of a branch)
#   tools/getbot.sh 4a9ab63 lab/opp/old -> lab/opp/old            (any commit)
#
# Where the bot is inside <ref>, first match wins:
#   'path: <dir>' line   in an annotated tag's message (version tags and ladder tags carry one)
#   bots/ourbot/         the working bot, from the move on (has bot.toml)
#   bots/ourbot/botv8/   commits and branches from before the move
#
# Only committed files are unpacked: uncommitted edits are never in the copy. dest is relative
# to the repo root, is wiped and rebuilt every run, and must not hold tracked files. The arena
# leaderboard names a bot after its folder, so the folder name is the name you see in results.
set -euo pipefail

if [[ $# -lt 1 || $# -gt 2 || $1 == -h || $1 == --help ]]; then
    sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
fi

cd "$(git rev-parse --show-toplevel)"
ref=$1
dest=${2:-lab/opp/${ref//\//-}}

commit=$(git rev-parse -q --verify "$ref^{commit}") || { echo "getbot: no such tag, branch or commit: $ref" >&2; exit 1; }

has() { git cat-file -e "$commit:$1" 2>/dev/null; }
tagpath=
if [[ $(git cat-file -t "refs/tags/$ref" 2>/dev/null) == tag ]]; then
    tagpath=$(git cat-file -p "refs/tags/$ref" | sed -n 's/^path: *//p' | head -1)
fi
if [[ -n $tagpath ]]; then
    has "$tagpath/bot.toml" || { echo "getbot: tag $ref says path: $tagpath, but $commit has no bot there" >&2; exit 1; }
    path=$tagpath
elif has bots/ourbot/bot.toml; then
    path=bots/ourbot
elif has bots/ourbot/botv8/bot.toml; then
    path=bots/ourbot/botv8
else
    echo "getbot: $ref ($commit) has no bot under bots/ourbot/" >&2
    exit 1
fi

dest=${dest%/}
if [[ -z $dest || $dest == . || $dest == /* || $dest == *..* ]]; then
    echo "getbot: dest must be a folder inside the repo, e.g. lab/opp/name (got '$dest')" >&2
    exit 1
fi
if [[ -n $(git ls-files -- "$dest") ]]; then
    echo "getbot: $dest holds tracked files; refusing to wipe it" >&2
    exit 1
fi

rm -rf -- "$dest"
mkdir -p -- "$dest"
git archive "$commit:$path" | tar -x -C "$dest"
echo "$dest  <-  $path @ $(git rev-parse --short "$commit") ($ref)"
