# Phase 16 — Encryption key recovery

Fernet keys are derived from `SECRET_KEY`, or `JWT_SECRET` when the secret key is empty. `encrypt_secret` uses only the current secret. `decrypt_secret` tries the current secret and then each comma-separated value in `FERNET_PREVIOUS_SECRETS`. Invalid ciphertext returns an empty string and logs a fixed warning.

The development key was not rotated and no stored ciphertext was rewritten.

## Procedure

1. Keep `SECRET_KEY` and `JWT_SECRET` in a secrets manager. Do not commit them.
2. To rotate, set the new value as `SECRET_KEY` and put the previous value in `FERNET_PREVIOUS_SECRETS`. New writes use the new key. Old ciphertext still decrypts.
3. Re-encrypt stored secrets, then remove the previous value.
4. If both the current and previous secrets are lost, ciphertext cannot be decrypted. Restore the key from the secrets-manager backup before restoring the database. There is no application backdoor.

`backend/tests/test_production_readiness.py` checks a round trip, rejection after the key changes, decryption with that key listed as previous, and invalid ciphertext. The diagnostic payload does not contain the test secret.

Backups of the database contain ciphertext, not the key. The key backup is a separate operator duty and was not copied into this repository.
