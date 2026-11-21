import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Site:
    id: str
    name: str
    allowed_origins: tuple[str, ...]
    documents_dir: Path


def load_sites(config_path: Path, documents_root: Path) -> dict[str, Site]:
    root = documents_root.resolve()
    data = json.loads(config_path.read_text(encoding="utf-8"))
    sites: dict[str, Site] = {}
    for row in data.get("sites", []):
        site_id = row["id"]
        if not site_id.replace("-", "").replace("_", "").isalnum():
            raise ValueError(f"Invalid site id: {site_id}")
        docs = (root / row["documents_dir"]).resolve()
        if root not in docs.parents:
            raise ValueError("documents_dir must stay inside the documents root")
        sites[site_id] = Site(site_id, row["name"], tuple(row.get("allowed_origins", [])), docs)
    if not sites:
        raise ValueError("At least one site must be configured")
    return sites
