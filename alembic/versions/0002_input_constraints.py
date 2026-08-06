import sqlalchemy as sa

from alembic import op

revision = "0002_input_constraints"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "clicks", "clid", type_=sa.String(64), existing_type=sa.String(), existing_nullable=False
    )
    op.alter_column(
        "payments", "clid", type_=sa.String(64), existing_type=sa.String(), existing_nullable=False
    )
    op.create_check_constraint("ck_clicks_clid_nonempty", "clicks", "char_length(clid) >= 1")
    op.create_check_constraint("ck_clicks_ad_id_positive", "clicks", "ad_id >= 1")
    op.create_check_constraint("ck_clicks_click_spend_nonneg", "clicks", "click_spend >= 0")
    op.create_check_constraint("ck_payments_clid_nonempty", "payments", "char_length(clid) >= 1")
    op.create_check_constraint("ck_payments_payout_nonneg", "payments", "payout >= 0")


def downgrade() -> None:
    op.drop_constraint("ck_payments_payout_nonneg", "payments", type_="check")
    op.drop_constraint("ck_payments_clid_nonempty", "payments", type_="check")
    op.drop_constraint("ck_clicks_click_spend_nonneg", "clicks", type_="check")
    op.drop_constraint("ck_clicks_ad_id_positive", "clicks", type_="check")
    op.drop_constraint("ck_clicks_clid_nonempty", "clicks", type_="check")
    op.alter_column(
        "payments", "clid", type_=sa.String(), existing_type=sa.String(64), existing_nullable=False
    )
    op.alter_column(
        "clicks", "clid", type_=sa.String(), existing_type=sa.String(64), existing_nullable=False
    )
