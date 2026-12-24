"""Checks that every table from the architecture document is defined."""

from app.models import Base

EXPECTED_TABLES = {
    "profiles",
    "targets",
    "attacks",
    "defense_configs",
    "campaigns",
    "campaign_results",
    "guard_api_keys",
}


def test_all_tables_are_registered():
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_campaign_results_cascade_when_campaign_deleted():
    fk = next(iter(Base.metadata.tables["campaign_results"].c.campaign_id.foreign_keys))
    assert fk.ondelete == "CASCADE"


def test_target_api_key_is_stored_as_bytes_not_text():
    column = Base.metadata.tables["targets"].c.encrypted_api_key
    assert column.type.python_type is bytes
