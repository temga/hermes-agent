#!/usr/bin/env bash
# Bifrost edition: network-isolated bundle smoke for macOS.
#
# Wraps the shared installer smoke (tests/install/macos-bundle-smoke.sh) in a
# blackhole proxy: every outbound request that honors proxy env vars gets a
# 403 and only loopback stays open for the chat driver's mock provider. A
# green run proves the bundled app installs, creates a profile, starts its
# gateway and chats with no access to github.com / pypi.org / nodejs.org /
# registry.npmjs.org. (Electron's own network stack may ignore env proxies;
# the runtime chat path — Python httpx — honors them, and update probes that
# slip through only prove the app degrades gracefully offline.)
set -euo pipefail
fail() { printf '%s\n' "bifrost bundle smoke: $*" >&2; exit 1; }

artifact= arch= commit= tag= work= out=
while (($#)); do
  (($# >= 2)) || fail "Missing value for $1"
  case "$1" in
    --artifact) artifact=$2;; --arch) arch=$2;; --commit) commit=$2;;
    --tag) tag=$2;; --work) work=$2;; --out) out=$2;;
    *) fail "Unknown argument: $1";;
  esac
  shift 2
done
[[ -f $artifact && $artifact == /* && -n $work && -n $out && -n $arch && -n $commit ]] \
  || fail 'Absolute --artifact plus --arch/--commit/--work/--out are required'

repo="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd -P)"
proxy_port=$(/usr/bin/python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
/usr/bin/python3 "$repo/scripts/bifrost/blackhole_proxy.py" "$proxy_port" &
proxy_pid=$!
cleanup() {
  status=$?
  kill "$proxy_pid" 2>/dev/null || true
  wait "$proxy_pid" 2>/dev/null || true
  exit "$status"
}
trap cleanup EXIT

export HTTPS_PROXY="http://127.0.0.1:$proxy_port" HTTP_PROXY="http://127.0.0.1:$proxy_port" \
       ALL_PROXY="http://127.0.0.1:$proxy_port"
export NO_PROXY="127.0.0.1,localhost,::1"
export no_proxy="$NO_PROXY"

smoke_args=(--artifact "$artifact" --arch "$arch" --commit "$commit" --work "$work" --out "$out")
[[ -n $tag ]] && smoke_args+=(--tag "$tag")
# Bifrost edition: do NOT exec — the EXIT trap must reap blackhole_proxy.py.
bash "$repo/tests/install/macos-bundle-smoke.sh" "${smoke_args[@]}"
