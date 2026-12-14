#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../worker"
mkdir -p ../dist
node_modules/.bin/esbuild src/index.ts --bundle --format=esm --external:cloudflare:* --loader:.md=text --loader:.sql=text --outfile=../dist/worker.mjs
