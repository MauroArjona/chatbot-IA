from app.agents.nodes import _catalog_search_terms, _panalera_catalog_override


def test_panalera_routes_unaccented_nail_clipper_query_to_accessories():
    assert _panalera_catalog_override("corta unas hay") == ("cortaúñas", "accesorios")


def test_panalera_routes_accented_nail_clipper_query_to_accessories():
    assert _panalera_catalog_override("¿Tienen cortauñas para bebé?") == ("cortaúñas", "accesorios")


def test_panalera_does_not_override_other_catalog_queries():
    assert _panalera_catalog_override("¿Tienen pañales Pampers talle G?") is None


def test_nail_clipper_search_checks_common_catalog_spellings():
    assert _catalog_search_terms("cortaúñas", "accesorios") == ["cortaúñas", "corta uñas", "cortaunas"]


def test_section_only_catalog_search_keeps_empty_search_term():
    assert _catalog_search_terms("", "accesorios") == [""]
