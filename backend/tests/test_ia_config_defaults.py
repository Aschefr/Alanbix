"""The AI settings always carry a temperature (the admin page showed "NaN" when none had been saved)."""
from app import models
from app.routers.ia import DEFAULT_TEMPERATURE, get_effective_config


def test_temperature_when_nothing_is_saved(db_session):
    assert get_effective_config(db_session)["temperature"] == DEFAULT_TEMPERATURE


def test_temperature_added_to_settings_saved_without_it(db_session):
    db_session.add(models.SystemConfig(key="ia_settings", value={"model": "gemma", "context_window": 16384}))
    db_session.commit()
    assert get_effective_config(db_session)["temperature"] == DEFAULT_TEMPERATURE


def test_saved_temperature_is_kept(db_session):
    db_session.add(models.SystemConfig(key="ia_settings", value={"model": "gemma", "temperature": 0.7}))
    db_session.commit()
    assert get_effective_config(db_session)["temperature"] == 0.7
