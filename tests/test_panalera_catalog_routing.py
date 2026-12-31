from app.agents.nodes import (
    _catalog_search_terms,
    _panalera_catalog_overview,
    _panalera_catalog_override,
    _panalera_diaper_override,
    make_catalog_search,
)
from app.config import Settings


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


def test_broad_diaper_query_uses_diaper_section_without_searching_name():
    assert _panalera_diaper_override("¿Tienen pañales?") == ("", "panales", "")


def test_diaper_size_query_extracts_xg_and_does_not_send_category_as_name():
    assert _panalera_diaper_override("¿Tienen pañales XG?") == ("", "panales", "XG")


def test_standalone_xg_is_treated_as_diaper_size():
    assert _panalera_diaper_override("XG") == ("", "panales", "XG")


def test_diaper_brand_is_preserved_while_size_is_extracted():
    assert _panalera_diaper_override("Pampers pañales talle XG") == ("pampers", "panales", "XG")


def test_catalog_overview_is_not_a_product_name_search():
    assert _panalera_catalog_overview("¿Qué productos venden?")


def test_size_search_filters_variants_and_returns_size_specific_stock(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"data": [
                {
                    "id": 11,
                    "name": "Pañales talle M",
                    "price": 100,
                    "stock": 9,
                    "talles": [
                        {"talle": "M", "stock": 9, "price": 100},
                        {"talle": "XG", "stock": 3, "price": 140},
                    ],
                },
                {"id": 12, "name": "Pañales talle M", "talles": [{"talle": "M", "stock": 4, "price": 90}]},
            ]}

    def fake_get(url, *, params, timeout):
        assert url.endswith("/v1/products")
        assert params["section"] == "panales"
        assert params["perPage"] == 1000
        assert "search" not in params
        return Response()

    monkeypatch.setattr("app.agents.nodes.httpx.get", fake_get)
    result = make_catalog_search(Settings())({
        "catalog_query": "",
        "catalog_section": "panales",
        "catalog_size": "xg",
    })
    assert [product["id"] for product in result["catalog_products"]] == [11]
    assert result["catalog_products"][0]["stock"] == 3
    assert result["catalog_products"][0]["talles"] == [{"talle": "XG", "stock": 3, "price": 140}]
