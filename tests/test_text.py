"""Query cleaning: what real users (and models) type before a place or a station."""

import pytest

from agent.tools.text import clean_place, clean_station, fold, is_here, place_key


@pytest.mark.parametrize("raw, clean", [
    ("ao pé do NorteShopping", "NorteShopping"),
    ("perto de Matosinhos", "Matosinhos"),
    ("junto à Boavista", "Boavista"),
    ("em Braga", "Braga"),
    ("na zona de Vila Nova de Gaia", "Vila Nova de Gaia"),
    ("a caminho de Braga", "Braga"),
    ("Vila Nova de Gaia", "Vila Nova de Gaia"),     # inner "de" stays
    ("Nazaré", "Nazaré"),                           # starts with "Na" but is a name
    ("NorteShopping?", "NorteShopping"),
])
def test_clean_place(raw, clean):
    assert clean_place(raw) == clean


@pytest.mark.parametrize("raw, clean", [
    ("a bp da circunvalação", "bp circunvalação"),
    ("Galp da Avenida da Boavista", "Galp Avenida Boavista"),
    ("posto Repsol de Matosinhos", "Repsol Matosinhos"),
])
def test_clean_station(raw, clean):
    assert clean_station(raw) == clean


def test_fold():
    assert fold("Circunvalação") == "circunvalacao"


@pytest.mark.parametrize("query", [None, "", "here", "Here", "aqui", "perto de mim", "ao pé de mim",
                                   "a minha localização"])
def test_is_here(query):
    assert is_here(query)


@pytest.mark.parametrize("query", ["NorteShopping", "Aquilino Ribeiro", "Mira"])
def test_is_not_here(query):
    """Only the whole expression counts: names that start like "aqui" or "me" are places."""
    assert not is_here(query)

@pytest.mark.parametrize("label", ["São Pedro (Arganil)", "São Pedro, Arganil", "sao pedro  arganil"])
def test_place_key_ignores_how_the_label_was_written(label):
    assert place_key(label) == "sao pedro arganil"