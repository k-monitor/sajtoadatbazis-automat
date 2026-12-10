"""description_custom_prompt

The prompt of a description request can be edited on the /descriptions page before it is queued.
The edited system instruction and prompt are kept in the request, and the DescriptionProcessor
sends them instead of building the prompt, also when the request is generated again. NULL means
that the prompt is built from the KMDB when the request is processed.

Revision ID: b8e4d2a61f37
Revises: 6699d5cbc3fc
Create Date: 2026-12-10

"""
from typing import Sequence, Union

from alembic import op


revision: str = "b8e4d2a61f37"
down_revision: Union[str, Sequence[str], None] = "6699d5cbc3fc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE autokmdb_entity_descriptions
            ADD COLUMN custom_system_instruction MEDIUMTEXT NULL AFTER prompt,
            ADD COLUMN custom_prompt MEDIUMTEXT NULL AFTER custom_system_instruction
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE autokmdb_entity_descriptions
            DROP COLUMN custom_prompt,
            DROP COLUMN custom_system_instruction
        """
    )
