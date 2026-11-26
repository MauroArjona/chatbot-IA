import json
from pathlib import Path

import pytest

from app.sites import load_sites


def test_site_document_roots_are_separate():
    root = Path(__file__).resolve().parent.parent
    sites = load_sites(root / "sites.json", root / "documents")
    assert sites["vue-node"].documents_dir != sites["sur-en-precios"].documents_dir
    assert all(site.documents_dir.is_relative_to((root / "documents").resolve()) for site in sites.values())
    assert sites["sur-en-precios"].name == "Sur en Precios"
    assert "https://surenprecios.unp.edu.ar" in sites["sur-en-precios"].allowed_origins
    assert sites["sur-en-precios"].contact["email"] == "observatorioFCE@gmail.com"


def test_documents_cannot_escape_their_root(tmp_path):
    config = tmp_path / "sites.json"
    config.write_text(json.dumps({"sites": [{
        "id": "unsafe", "name": "Unsafe", "documents_dir": "../../outside",
    }]}), encoding="utf-8")
    with pytest.raises(ValueError, match="inside the documents root"):
        load_sites(config, tmp_path / "documents")
