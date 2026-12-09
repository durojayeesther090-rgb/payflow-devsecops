#!/usr/bin/env bash
# Seeds the dev-mode Vault for PayFlow. Dev mode is in-memory, so re-run this
# whenever the Vault pod restarts, passing the CURRENT password so DB and Vault stay in sync:
#   LEDGER_DB_PASSWORD=$(kubectl get secret ledger-db -n payflow -o jsonpath='{.data.password}' | base64 -d) ./scripts/vault-setup.sh
set -euo pipefail

PW="${LEDGER_DB_PASSWORD:-$(openssl rand -hex 24)}"
vault_exec() { kubectl exec -i -n vault vault-0 -- env VAULT_TOKEN=root vault "$@"; }

vault_exec auth enable kubernetes 2>/dev/null || echo "kubernetes auth already enabled"

kubectl exec -n vault vault-0 -- sh -c \
  'VAULT_TOKEN=root vault write auth/kubernetes/config kubernetes_host="https://$KUBERNETES_PORT_443_TCP_ADDR:443"'

vault_exec policy write payflow-read - <<'POLICY'
path "secret/data/payflow/ledger-db" {
  capabilities = ["read"]
}
POLICY

vault_exec write auth/kubernetes/role/payflow \
  bound_service_account_names=vso-payflow \
  bound_service_account_namespaces=payflow \
  token_policies=payflow-read \
  audience=vault \
  ttl=1h

vault_exec kv put secret/payflow/ledger-db password="$PW" >/dev/null
echo "Vault seeded."
