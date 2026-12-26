"""create AURIC foundation schema"""

from alembic import op
from database.base import Base
import database.models  # noqa: F401

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind)


def downgrade():
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
