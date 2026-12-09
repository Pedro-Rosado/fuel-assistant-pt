"""Clean what users (and models) write before searching (ADR-002).

Real queries carry Portuguese filler: "ao pé do NorteShopping", "a bp da
circunvalação". Search engines and trigram scores get worse with it, so it is
removed before geocoding and before the station search.
"""

from __future__ import annotations

import re
import unicodedata

# Leading expressions of place: "perto do X", "ao pé da X", "junto ao X", "em X"...
_PLACE_LEAD = re.compile(
    r"^\s*(?:(?:mesmo\s+)?(?:perto|ao\s+p[eé]|junto|pr[oó]ximo|a\s+caminho|na\s+zona|na\s+área|na\s+area)"
    r"\s*(?:d[eoa]s?|a[oà]s?|à)?|em|no|na|nos|nas)\s+",
    re.IGNORECASE,
)

# Small words that carry no meaning in a station name search
_STOPWORDS = {"o", "a", "os", "as", "do", "da", "dos", "das", "de", "no", "na", "nos", "nas",
              "em", "ao", "à", "aos", "às", "posto", "bomba", "estação", "estacao", "servico", "serviço"}


# What the model (or the user) writes when the place is "where I am"
_HERE = {"here", "me", "my location", "current location", "aqui", "perto de mim", "ao pe de mim",
         "a minha localizacao", "minha localizacao", "onde estou"}


def fold(text: str) -> str:
    """Lowercase without accents: 'Circunvalação' -> 'circunvalacao'."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def is_here(query: str | None) -> bool:
    """True for "here", "aqui", "perto de mim"...: use the location the user shared."""
    return query is None or fold(query).strip(" ?!.,") in _HERE | {""}


def clean_place(query: str) -> str:
    """'ao pé do NorteShopping' -> 'NorteShopping'. Inner words are kept
    ('Vila Nova de Gaia' stays whole); only the leading expression goes."""
    cleaned = _PLACE_LEAD.sub("", query, count=1).strip(" ?!.,")
    return cleaned or query.strip()


def place_key(text: str) -> str:
    """Comparable form of a place label: 'São Pedro (Arganil)' and 'São Pedro, Arganil'
    both become 'sao pedro arganil'."""
    return " ".join(re.sub(r"[(),;]", " ", fold(text)).split())


def clean_station(query: str) -> str:
    """'a bp da circunvalação' -> 'bp circunvalação'."""
    words = [w for w in re.split(r"\s+", query.strip(" ?!.,")) if w and w.lower() not in _STOPWORDS]
    return " ".join(words) or query.strip()