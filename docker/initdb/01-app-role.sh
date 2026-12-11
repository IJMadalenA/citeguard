#!/usr/bin/env bash
set -euo pipefail

if [[ ! ${APP_DB_PASSWORD:-} =~ ^[A-Za-z0-9]+$ ]]; then
    echo "APP_DB_PASSWORD must be set and alphanumeric (^[A-Za-z0-9]+$)" >&2
    exit 1
fi

psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'citeguard_app') THEN
            CREATE ROLE citeguard_app LOGIN PASSWORD '${APP_DB_PASSWORD}';
        END IF;
    END
    \$\$;

    GRANT CONNECT ON DATABASE "${POSTGRES_DB}" TO citeguard_app;
    GRANT USAGE ON SCHEMA public TO citeguard_app;

    ALTER DEFAULT PRIVILEGES FOR ROLE "${POSTGRES_USER}" IN SCHEMA public
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO citeguard_app;

    ALTER DEFAULT PRIVILEGES FOR ROLE "${POSTGRES_USER}" IN SCHEMA public
        GRANT USAGE, SELECT ON SEQUENCES TO citeguard_app;
EOSQL
