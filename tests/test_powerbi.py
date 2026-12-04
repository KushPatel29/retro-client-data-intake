"""The Power BI project is generated in code (powerbi/build_pbip.py) and opened by hand in Desktop.

These tests catch, without Desktop, the failures that make a hand-written PBIP open empty or wrong:

* every report file validates against the Microsoft JSON schema it declares (additionalProperties: false, so a
  mistyped property fails); schemas come from a local clone of microsoft/json-schemas (PBIR_SCHEMAS_DIR) or the
  web, and the test skips loudly if neither is reachable,
* every field a visual uses exists in the semantic model, and every [reference] in a measure resolves,
* the CSVs the model imports have exactly the columns the model declares, and every key in a fact exists in its
  dimension (a relationship to a missing key silently drops rows),
* every visual has alt text; every page links to every other page,
* the figures the report will show agree with the pipeline's own run summary.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "powerbi"
SM = PBI / "RetroIntake.SemanticModel" / "definition"
RP = PBI / "RetroIntake.Report"
DATA = PBI / "data"
SCHEMA_PREFIX = "https://developer.microsoft.com/json-schemas/"


# ---------------------------------------------------------------- model parsing
def model():
    tables, measures = {}, set()
    for f in (SM / "tables").glob("*.tmdl"):
        text = f.read_text(encoding="utf-8")
        name = re.search(r"^table (\S+)", text, re.M).group(1)
        tables[name] = set(re.findall(r"^\tcolumn (\S+)", text, re.M))
        for m in re.findall(r"^\tmeasure (?:'([^']+)'|(\S+)) =", text, re.M):
            measures.add(m[0] or m[1])
    return tables, measures


TABLES, MEASURES = model()


def visual_files():
    return sorted((RP / "definition" / "pages").rglob("visual.json"))


def fields(obj):
    """Every (kind, entity, property) a report object refers to."""
    if isinstance(obj, dict):
        for kind in ("Column", "Measure"):
            if kind in obj and isinstance(obj[kind], dict) and "Property" in obj[kind]:
                yield kind, obj[kind]["Expression"]["SourceRef"]["Entity"], obj[kind]["Property"]
        for v in obj.values():
            yield from fields(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from fields(v)


# ---------------------------------------------------------------- structure
def test_project_has_six_pages_a_guide_and_a_model():
    pages = json.loads((RP / "definition" / "pages" / "pages.json").read_text())["pageOrder"]
    assert len(pages) == 7
    assert len(TABLES) == 15 and len(MEASURES) > 100


@pytest.mark.parametrize("path", visual_files() + sorted((RP / "definition" / "pages").rglob("page.json")),
                         ids=lambda p: str(p.relative_to(RP)))
def test_every_field_exists_in_the_model(path):
    for kind, entity, prop in fields(json.loads(path.read_text(encoding="utf-8"))):
        assert entity in TABLES, f"{path}: unknown table {entity}"
        if kind == "Measure":
            assert entity == "_Measures" and prop in MEASURES, f"{path}: unknown measure {prop}"
        else:
            assert prop in TABLES[entity], f"{path}: unknown column {entity}[{prop}]"


def test_every_measure_reference_resolves():
    text = (SM / "tables" / "_Measures.tmdl").read_text(encoding="utf-8").split("\tpartition _Measures")[0]
    qualified = set(re.findall(r"(\w+)\[([^\]]+)\]", text))
    for table, col in qualified:
        assert table in TABLES and col in TABLES[table], f"unknown column {table}[{col}]"
    no_table = {m for m in re.findall(r"(?<![\w\]])\[([^\]]+)\]", text)}
    for ref in no_table:
        assert ref.startswith("@") or ref in MEASURES, f"unknown measure [{ref}]"


def test_relationships_join_existing_columns():
    for frm, to in re.findall(r"fromColumn: (\S+)\n\ttoColumn: (\S+)", (SM / "relationships.tmdl").read_text()):
        for ref in (frm, to):
            t, c = ref.split(".")
            assert c in TABLES[t], ref


def test_every_visual_has_alt_text():
    for f in visual_files():
        v = json.loads(f.read_text(encoding="utf-8"))
        alt = v["visual"]["visualContainerObjects"]["general"][0]["properties"]["altText"]["expr"]["Literal"]["Value"]
        assert len(alt.strip("'")) > 10, f


def test_every_page_navigates_to_every_page():
    pages = json.loads((RP / "definition" / "pages" / "pages.json").read_text())["pageOrder"]
    for p in pages:
        targets = set()
        for f in (RP / "definition" / "pages" / p / "visuals").rglob("visual.json"):
            for link in json.loads(f.read_text())["visual"].get("visualContainerObjects", {}).get("visualLink", []):
                sec = link["properties"].get("navigationSection")
                if sec:
                    targets.add(sec["expr"]["Literal"]["Value"].strip("'"))
        assert targets == set(pages), p


def test_drill_through_page_is_bound_to_its_filters():
    page = json.loads((RP / "definition" / "pages" / "p_detail" / "page.json").read_text())
    names = {f["name"] for f in page["filterConfig"]["filters"]}
    assert page["pageBinding"]["type"] == "Drillthrough"
    assert {p["boundFilter"] for p in page["pageBinding"]["parameters"]} == names


# ---------------------------------------------------------------- data
@pytest.mark.parametrize("table", sorted(t for t in TABLES if t != "_Measures"))
def test_csv_columns_match_the_model(table):
    header = pd.read_csv(DATA / f"{table}.csv", nrows=0).columns
    assert set(header) == TABLES[table]


def test_every_fact_key_exists_in_its_dimension():
    for frm, to in re.findall(r"fromColumn: (\S+)\n\ttoColumn: (\S+)", (SM / "relationships.tmdl").read_text()):
        (ft, fc), (dt, dc) = frm.split("."), to.split(".")
        facts = pd.read_csv(DATA / f"{ft}.csv", dtype=str)[fc].dropna()
        dims = pd.read_csv(DATA / f"{dt}.csv", dtype=str)[dc]
        assert dims.is_unique, f"{dt}.{dc} is not unique"
        assert set(facts) <= set(dims), f"{ft}.{fc} has keys missing from {dt}"


def test_report_figures_agree_with_the_run():
    """The definitions behind the report's headline measures, recomputed from the CSVs it imports."""
    ff = pd.read_csv(DATA / "fact_file.csv")
    run = pd.read_csv(DATA / "fact_run.csv").iloc[0]
    go = ff[ff.decision == "GO"]
    assert (go.row_count - go.critical_rows).sum() == run.records_loaded            # Records Loaded
    assert ff.critical_rows.sum() == run.records_held_back                          # Records Held Back
    assert len(pd.read_csv(DATA / "fact_exception.csv")) > 0                        # Exceptions
    det = pd.read_csv(DATA / "fact_rule_detection.csv")
    assert det.planted.sum() == run.planted and det.caught.sum() == run.caught      # Problems Planted / Caught
    rf = pd.read_csv(DATA / "fact_rollforward.csv")
    unexplained = (rf.opening_active - rf.lapsed - rf.claims_terminations + rf.new_business + rf.late_reported
                   - rf.disappeared - rf.closing_active)
    assert (unexplained == 0).all()                                                 # Unexplained Movement
    assert run.critical_in_production == 0


# ---------------------------------------------------------------- schemas
def _schema_store():
    local = os.environ.get("PBIR_SCHEMAS_DIR")
    cache: dict[str, dict] = {}

    def load(url: str) -> dict:
        url = url.split("#")[0]
        if url not in cache:
            if local:
                cache[url] = json.loads(Path(local, url.removeprefix(SCHEMA_PREFIX)).read_text(encoding="utf-8"))
            else:
                with urllib.request.urlopen(url, timeout=30) as r:
                    cache[url] = json.loads(r.read())
        return cache[url]
    return load


_LOAD = _schema_store()
REPORT_JSON = sorted(p for p in (PBI).rglob("*.json") if "StaticResources" not in p.parts and ".pbi" not in p.parts)


@pytest.mark.parametrize("path", REPORT_JSON, ids=lambda p: str(p.relative_to(PBI)))
def test_report_files_match_their_microsoft_schema(path):
    jsonschema = pytest.importorskip("jsonschema")
    referencing = pytest.importorskip("referencing")
    doc = json.loads(path.read_text(encoding="utf-8"))
    url = doc.get("$schema")
    assert url and url.startswith(SCHEMA_PREFIX), f"{path} declares no Microsoft schema"
    load = _LOAD
    try:
        schema = load(url)
    except Exception as exc:  # the schema host or the local clone is not available: say so, do not fail
        pytest.skip(f"schema not reachable ({exc}); set PBIR_SCHEMAS_DIR to a clone of microsoft/json-schemas")
    registry = referencing.Registry(retrieve=lambda uri: referencing.Resource.from_contents(load(uri)))
    validator = jsonschema.Draft7Validator(schema, registry=registry) if "draft-07" in schema.get("$schema", "") \
        else jsonschema.validators.validator_for(schema)(schema, registry=registry)
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.path))
    assert not errors, "\n".join(f"{list(e.path)}: {e.message[:300]}" for e in errors[:5])


def test_committed_project_matches_the_generator(tmp_path, monkeypatch):
    """The project in git is exactly what build_pbip.py writes: nobody edited the output by hand."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("build_pbip", PBI / "build_pbip.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "HERE", tmp_path)
    monkeypatch.setattr(mod, "SM", tmp_path / "RetroIntake.SemanticModel")
    monkeypatch.setattr(mod, "RP", tmp_path / "RetroIntake.Report")
    mod.write_semantic_model()
    mod.write_report()
    for built in sorted(p for p in tmp_path.rglob("*") if p.is_file()):
        committed = PBI / built.relative_to(tmp_path)
        assert committed.exists(), f"{committed} is generated but not committed"
        assert committed.read_bytes() == built.read_bytes(), f"{committed} differs from the generator; rerun build_pbip.py"
