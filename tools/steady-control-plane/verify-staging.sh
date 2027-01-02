#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Staging only. Requires Bash, GNU timeout, OpenSSL 3.5+ and curl.
set +x
set -euo pipefail
export LC_ALL=C
operator=scp-staging.yubi-os.com
device=scp-devices-staging.yubi-os.com

# ADR-025 checks default negotiation. Do not force a TLS group.
for host in "$operator" "$device"; do
    if ! tls=$(timeout 20 openssl s_client -brief -connect "$host:443" \
        -servername "$host" -verify_hostname "$host" -verify_return_error </dev/null 2>&1) ||
        ! grep -Fxq 'Verification: OK' <<<"$tls" ||
        ! grep -Fxq 'Protocol version: TLSv1.3' <<<"$tls" ||
        ! grep -Fxq 'Negotiated TLS1.3 group: X25519MLKEM768' <<<"$tls"; then
        echo "$host failed certificate or default hybrid TLS verification" >&2
        exit 1
    fi
    echo "$host verified TLSv1.3 X25519MLKEM768"
done

# Ignore ~/.curlrc. Never follow redirects or print Access login parameters.
probe() {
    curl --disable --silent --show-error --proto '=https' --max-time 20 \
        --output /dev/null --write-out '%{http_code} %{redirect_url}' "$@"
}

login='^30[12378] https://[a-z0-9-]+\.cloudflareaccess\.com/cdn-cgi/access/login/'
for path in / /v1/fleet; do
    result=$(probe "https://$operator$path")
    if [[ ! $result =~ $login ]]; then
        echo "$operator$path expected Access login, got ${result%% *}" >&2
        exit 1
    fi
    echo "$operator$path denied anonymous access (${result%% *})"
done

result=$(curl --disable --silent --show-error --proto '=https' --max-time 20 \
    --user-agent 'yubiOS-SCP/1.0 (device inventory)' --write-out ' %{http_code}' \
    --header 'Content-Type: application/json' --data '{}' "https://$device/v1/me/challenges")
if [[ $result != '{"error":"Valid client certificate required"} 403' ]]; then
    echo "$device did not return the expected certificate denial" >&2
    exit 1
fi
echo "$device denied anonymous challenge (403)"
