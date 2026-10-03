#!/usr/bin/env bash
# Builds the C++ port's tests (sanitizers on) into lab/cppport/bin/tests. Usage: build.sh
# zlib (-lz) reads the golden-case blobs (cases.cpp).
set -euo pipefail
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$root"
mkdir -p lab/cppport/bin
srcs=$(ls bots/ourbot/cpp/*.cpp | grep -v '/main.cpp$' || true)
g++ -std=c++20 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=undefined \
    -Ibots/ourbot/cpp -Ibots/ourbot/cpptests $srcs bots/ourbot/cpptests/*.cpp -o lab/cppport/bin/tests -lz
