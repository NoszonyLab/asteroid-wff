#!/bin/bash
# package.sh <absolute output directory>: the wheel, without a network; needs pip and setuptools
set -euo pipefail
umask 022
cd "$(dirname "$0")/.."
out=$1
version=$(sed -n 's/^version = "\(.*\)"$/\1/p' pyproject.toml)
if ! grep -qxF "__version__ = \"$version\"" src/wff2asteroid/__init__.py; then
    echo "pyproject.toml and __init__.py have different versions." >&2
    exit 1
fi
case ${GITHUB_REF:-} in
refs/tags/*)
    if [ "$GITHUB_REF" != "refs/tags/v$version" ]; then
        echo "The tag $GITHUB_REF is not the version $version." >&2
        exit 1
    fi
    ;;
esac
SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
export SOURCE_DATE_EPOCH
work=$(mktemp -d)
git archive HEAD | tar -x -C "$work"
python3 -m pip wheel -q --no-deps --no-index --no-build-isolation -w "$out" "$work"
