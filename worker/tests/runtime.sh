set -eu
mkdir -p .wrangler/test-data
node_modules/.bin/esbuild tests/runtime.js --bundle --format=esm --external:cloudflare:* --loader:.md=text --loader:.sql=text --outfile=.wrangler/runtime.js
node_modules/.bin/workerd test tests/runtime.capnp
