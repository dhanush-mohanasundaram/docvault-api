
from alembic import op

revision = "docvault_search_001"
down_revision = "e692db94e6dc"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE INDEX ix_documents_search
        ON documents
        USING GIN (
            to_tsvector(
                'english',
                title || ' ' || COALESCE(description, '')
            )
        )
    """)


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_search")
