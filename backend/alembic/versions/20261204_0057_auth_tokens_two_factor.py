"""Allow two_factor auth tokens (TokenPurpose.TWO_FACTOR).

Migration 0002 created the purpose CHECK with only ('verify_email','reset_password','refresh');
TokenPurpose has since gained 'two_factor' (auth_service writes those rows). On PostgreSQL
the old CHECK rejects 2FA challenge inserts.
"""

from typing import Sequence, Union

from alembic import op

revision: str = "0057"
down_revision: Union[str, None] = "0056"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name if bind is not None else ""
    if dialect != "postgresql":
        return
    op.execute(
        """
        DO $$
        DECLARE
            cname text;
        BEGIN
            SELECT conname INTO cname
            FROM pg_constraint
            WHERE conrelid = 'auth_tokens'::regclass AND contype = 'c' AND conname LIKE '%token_purpose%';
            IF cname IS NOT NULL THEN
                EXECUTE 'ALTER TABLE auth_tokens DROP CONSTRAINT ' || quote_ident(cname);
            END IF;
        END $$;
        """
    )
    op.execute(
        "ALTER TABLE auth_tokens ADD CONSTRAINT ck_auth_tokens_token_purpose "
        "CHECK (purpose IN ('verify_email', 'reset_password', 'refresh', 'two_factor'))"
    )


def downgrade() -> None:
    bind = op.get_bind()
    dialect = bind.dialect.name if bind is not None else ""
    if dialect != "postgresql":
        return
    op.execute("ALTER TABLE auth_tokens DROP CONSTRAINT IF EXISTS ck_auth_tokens_token_purpose")
    op.execute(
        """
        DO $$
        DECLARE
            cname text;
        BEGIN
            SELECT conname INTO cname
            FROM pg_constraint
            WHERE conrelid = 'auth_tokens'::regclass AND contype = 'c' AND conname LIKE '%token_purpose%';
            IF cname IS NOT NULL THEN
                EXECUTE 'ALTER TABLE auth_tokens DROP CONSTRAINT ' || quote_ident(cname);
            END IF;
        END $$;
        """
    )
    op.execute(
        "ALTER TABLE auth_tokens ADD CONSTRAINT ck_auth_tokens_token_purpose "
        "CHECK (purpose IN ('verify_email', 'reset_password', 'refresh'))"
    )
