# Staging secret files

Create these files on the staging host. Do not commit them. One value per file, with no quotes. Mode `0600` on a Unix host. Database and Redis passwords must differ. Signing keys must be at least 32 characters. Allowed characters are letters, digits, and `_./:+@=-`.

Required:

- `postgres_password`
- `redis_password`
- `secret_key`
- `jwt_secret`
- `payment_key_id`
- `payment_secret`
- `payment_webhook_secret`

Optional:

- `fernet_previous_secrets`
- `smtp_password`
- `alert_webhook_url`

The application still receives `DATABASE_URL` and `REDIS_URL` in its environment. The staging entrypoint builds those URLs from these files and percent-encodes reserved characters. Redis reads `requirepass` from a mode `0600` file inside the container, not from a command argument.
