# Runtime overlay loader: merges the shared catalog with the active profile's
# additions. Executed after the profile fragment so the original function globals
# (assets_dir, _validate_catalog, SmError, ...) remain unchanged.

import json
from collections import OrderedDict
from typing import TYPE_CHECKING

from sm_core import SmError, _validate_catalog, assets_dir

if TYPE_CHECKING:
    from typing import cast

    # Set by sm_lib.activate() before this file is exec'd into the namespace.
    ACTIVE_PROFILE = cast(str, None)
    _recipes_cache: tuple[dict, dict[str, dict]] | None

# Overlay file per bucket. Kept as literals so the files are statically traceable.
PROFILE_CATALOGS = {
    "main-plus": "recipes-main-plus.jsonc",
    "extras-plus": "recipes-extras-plus.jsonc",
    "extras-cn": "recipes-extras-cn.jsonc",
    "official": "recipes-official.jsonc",
}


def _load_recipes_catalog() -> tuple[dict, dict[str, dict]]:
    global _recipes_cache
    if _recipes_cache is not None:
        return _recipes_cache
    common_path = assets_dir() / "recipes-common.jsonc"
    overlay_path = assets_dir() / PROFILE_CATALOGS[ACTIVE_PROFILE]
    try:
        common = json.loads(
            common_path.read_text(encoding="utf-8"), object_pairs_hook=OrderedDict
        )
        overlay = json.loads(
            overlay_path.read_text(encoding="utf-8"), object_pairs_hook=OrderedDict
        )
    except FileNotFoundError as exc:
        raise SmError(f"recipe catalog missing: {exc.filename}") from exc
    except json.JSONDecodeError as exc:
        raise SmError(f"recipe catalog is invalid JSON: {exc}") from exc
    merged = dict(common)
    for key, value in overlay.items():
        if key in ("recipes", "param_docs", "_param_docs_order"):
            continue
        merged[key] = value
    recipes = list(common.get("recipes", []))
    for recipe in overlay.get("recipes", []):
        found = next(
            (i for i, r in enumerate(recipes) if r["id"] == recipe["id"]), None
        )
        if found is None:
            recipes.append(recipe)
        else:
            recipes[found] = recipe
    merged["recipes"] = recipes
    params = dict(common.get("param_docs", {}))
    for key, value in overlay.get("param_docs", {}).items():
        if value is None:
            params.pop(key, None)
        else:
            params[key] = value
    order = overlay.get("_param_docs_order")
    if order is not None:
        params = {k: params[k] for k in order if k in params}
    merged["param_docs"] = params
    catalog = OrderedDict()
    for key in (
        "schema",
        "default_recipe",
        "summary_sections",
        "readme",
        "param_docs",
        "recipes",
    ):
        if key in merged:
            catalog[key] = merged[key]
    for key, value in merged.items():
        if key not in catalog:
            catalog[key] = value
    _validate_catalog(catalog, overlay_path)
    index = {item["id"]: item for item in catalog["recipes"]}
    _recipes_cache = (catalog, index)
    return _recipes_cache
