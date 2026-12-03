# Phase 15 — Secrets and encryption

`encrypt_secret` and `decrypt_secret` in `backend/app/services/platform_settings_service.py` use Fernet. The key is the URL-safe base64 of SHA-256 over `SECRET_KEY`, or `JWT_SECRET` when the secret key is empty. Encryption always uses the current secret. Decryption tries the current secret and then each comma-separated value in `FERNET_PREVIOUS_SECRETS`.

The development key was not rotated and no ciphertext was rewritten.

## Lifecycle

1. Production supplies `SECRET_KEY` and `JWT_SECRET` through the process environment or a secrets manager. They are not committed.
2. To rotate, set the new secret as `SECRET_KEY` and put the old secret in `FERNET_PREVIOUS_SECRETS`. Existing ciphertext still decrypts. New writes use the new key.
3. After every stored secret has been re-encrypted under the new key, remove the previous secret.
4. A lost current key and a lost previous key cannot be recovered from ciphertext. Restore the key from the secrets-manager backup before restoring the database. There is no application backdoor.

OTP values are not a credential scope. Destination credentials are stored per destination, candidate, and scope. Invalid ciphertext returns an empty string and logs `Could not decrypt a stored secret` without the secret or the ciphertext.

`backend/tests/test_production_readiness.py` covers production rejection of SQLite, wildcard CORS, and an empty Redis URL; a diagnostic payload that does not contain the test secret; a round trip; rejection after the current key changes; decryption when that key is listed as previous; and invalid ciphertext. Command and counts are in the Phase 15 audit.
