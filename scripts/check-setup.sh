#!/bin/sh
set -eu
repo=$(cd "$(dirname "$0")/.." && pwd)
commit=$(git -C "$repo" rev-parse "${1:-HEAD}^{commit}")
work=$(mktemp -d /tmp/aloha-setup.XXXXXX)
trap 'chmod -R u+w "$work"; rm -rf "$work"' EXIT
mkdir -p "$work/tmp" "$work/shim"

block() {
  git -C "$repo" show "$commit:README.md" | awk -v want="$1" '
    /^## / { inside = ($0 == "## Set up") }
    inside && !open && /^```sh$/ { open = 1; seen++; next }
    open && /^```$/ { open = 0; if (seen == want) { found = 1; exit } next }
    open && seen == want { print }
    END { if (!found) exit 1 }
  ' || { echo "no sh block $1 under '## Set up' in README.md" >&2; exit 1; }
}
block 1 > "$work/setup.sh"
block 2 > "$work/existing.sh"

documented=$(sed -n 's/.*--version \([0-9][0-9.]*\)$/\1/p' "$work/setup.sh")
pinned=$(git -C "$repo" show "$commit:workspace.blood" | sed -n 's/.*toolchain: "\([0-9.]*\)".*/\1/p')
[ "$documented" = "$pinned" ] || { echo "README installs Blood '$documented', workspace.blood pins '$pinned'" >&2; exit 1; }
beside=$(sed -n 's/.*BLOOD_TOOLCHAIN=\([0-9][0-9.]*\) .*/\1/p' "$work/existing.sh")
[ "$beside" = "$pinned" ] || { echo "README builds beside another Blood with '$beside', workspace.blood pins '$pinned'" >&2; exit 1; }

git init -q --bare "$work/origin.git"
git -C "$repo" push -q "$work/origin.git" "$commit:refs/heads/main"
git -C "$work/origin.git" symbolic-ref HEAD refs/heads/main

printf '#!/bin/sh\necho "the clang first on PATH is broken on purpose" >&2\nexit 1\n' > "$work/shim/clang"
chmod +x "$work/shim/clang"

if [ -x /bin/zsh ]; then shell='/bin/zsh -f'; else shell='/bin/bash --norc'; fi
system=/usr/bin:/bin:/usr/sbin:/sbin

new_home() {
  mkdir -p "$work/$1/home" "$work/$1/start"
  printf '[url "file://%s"]\n\tinsteadOf = https://github.com/keonik/aloha-html.git\n' "$work/origin.git" > "$work/$1/home/.gitconfig"
}
expect_one() {
  found=$(echo '<a href=/one>One</a>' | "$1" text a -)
  [ "$found" = One ] || { echo "the built aloha printed '$found', not 'One'" >&2; exit 1; }
}

new_home clean
cd "$work/clean/start"
env -i HOME="$work/clean/home" TMPDIR="$work/tmp" PATH="$work/shim:$system" $shell -e -x "$work/setup.sh"
expect_one "$work/clean/start/aloha-html/aloha"

new_home newer
cd "$work/newer/start"
newer() {
  env -i HOME="$work/newer/home" TMPDIR="$work/tmp" PATH="$work/newer/home/.blood/bin:$system" BLOOD_CC=/usr/bin/clang "$@"
}
curl -fsSL -o "$work/install.sh" https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.sh
newer sh "$work/install.sh"
before=$(newer blood --version)
newer git clone -q https://github.com/keonik/aloha-html.git
cd aloha-html
newer $shell -e -x "$work/existing.sh"
expect_one "$work/newer/start/aloha-html/aloha"
cd ..
[ "$(newer blood --version)" = "$before" ] || { echo "the command for an existing Blood changed the default from $before" >&2; exit 1; }

echo "ok: the documented setup works from clean, and beside $before, at $commit"
