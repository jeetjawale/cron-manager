#!/bin/bash
# Generate secure secrets for local development
# Usage: ./scripts/generate-secrets.sh >> .env

set -e

# Generate a secure random string
generate_secret() {
    local length=${1:-32}
    openssl rand -hex "$length" 2>/dev/null || head -c "$length" /dev/urandom | xxd -p | head -c "$((length * 2))"
}

echo "# Generated secrets - $(date -Iseconds)"
echo ""

# PostgreSQL password (16 bytes = 32 hex chars)
POSTGRES_PASSWORD=$(generate_secret 16)
echo "POSTGRES_PASSWORD=\"$POSTGRES_PASSWORD\""

# JWT secret key (32 bytes = 64 hex chars, exceeds minimum 32 char requirement)
JWT_SECRET_KEY=$(generate_secret 32)
echo "JWT_SECRET_KEY=\"$JWT_SECRET_KEY\""

# Field encryption key (32 bytes = 64 hex chars for AES-256)
FIELD_ENCRYPT_KEY=$(generate_secret 32)
echo "FIELD_ENCRYPT_KEY=\"$FIELD_ENCRYPT_KEY\""

echo ""
echo "# IMPORTANT: Store these secrets securely. Do not commit .env to git."
