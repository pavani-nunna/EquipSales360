"""Industrial Equipment Suite inside app.py.

The legacy modules open the project's own equipsales360.db by a path fixed at import time, so every runtime test runs in a
SUBPROCESS against a throw-away COPY of the whole project (with a copy of the original database). The real project database
is never opened by these tests.
"""
import ast
import json
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from tests.conftest import ORIGINAL_DB, ROOT

EQUIP_PAGES = ["Equipment Dashboard", "Territory Overview", "Customers & Leads", "Site Assessment", "Equipment Library", "Equipment Recommendation",
               "Equipment Comparison", "Productivity & ROI", "Sales Pipeline", "After-Sales (AMC)", "Field Activities", "Equipment Reports"]
MODULES = ["dashboard", "territory", "customers", "site_assessment", "library", "recommendation", "comparison", "roi", "sales", "after_sales",
           "field_activities", "reports"]


@pytest.fixture(scope="module")
def project_copy(tmp_path_factory):
    dst = tmp_path_factory.mktemp("proj") / "EquipSales360"
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns("data", "__pycache__", ".pytest_cache", "backups", "*.zip"))
    (dst / "data" / "backups").mkdir(parents=True)
    return dst


@pytest.fixture
def run_app(project_copy, tmp_path):
    """Run a snippet inside the project copy with a fresh copy of the ORIGINAL database. Returns the snippet's JSON result."""
    def _run(snippet):
        shutil.copy(ORIGINAL_DB, project_copy / "equipsales360.db")
        shutil.rmtree(project_copy / "data", ignore_errors=True)
        (project_copy / "data" / "backups").mkdir(parents=True)
        prelude = f"""
import json, os, sys, sqlite3
sys.path.insert(0, {str(project_copy)!r}); os.chdir({str(project_copy)!r})
from streamlit.testing.v1 import AppTest
at = AppTest.from_file({str(project_copy / "app.py")!r}, default_timeout=120).run()
def eq(name):
    at.sidebar.radio[1].set_value(name).run()
def problems():
    return [e.value for e in at.exception] + [e.value for e in at.error]
db = lambda q: sqlite3.connect({str(project_copy / "equipsales360.db")!r}).execute(q).fetchall()
"""
        proc = subprocess.run([sys.executable, "-c", prelude + textwrap.dedent(snippet)], capture_output=True, text=True, timeout=600)
        assert proc.returncode == 0, proc.stderr[-3000:]
        return json.loads(proc.stdout.strip().splitlines()[-1])
    return _run


# ---- static checks (no runtime) --------------------------------------------------------------
def test_ported_pages_never_call_set_page_config():
    """Expected: only app.py sets the page config."""
    for f in (ROOT / "pages").glob("equip_*.py"):
        calls = [n for n in ast.walk(ast.parse(f.read_text())) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "set_page_config"]
        assert not calls, f
    assert len(list((ROOT / "pages").glob("equip_*.py"))) == 12


def test_ported_bodies_are_identical_to_legacy_blocks():
    """Each ported page body parses to exactly the same statements as its block in legacy_app.py."""
    legacy = ast.parse((ROOT / "legacy_app.py").read_text())
    node = next(n for n in legacy.body if isinstance(n, ast.If) and "page" in ast.dump(n.test))
    blocks = []
    while True:
        blocks.append([ast.dump(s) for s in node.body])
        if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
            node = node.orelse[0]
        else:
            break
    assert len(blocks) == 12
    for mod, block in zip(MODULES, blocks):
        tree = ast.parse((ROOT / "pages" / f"equip_{mod}.py").read_text())
        body = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_body").body
        assert [ast.dump(s) for s in body] == block, mod


def test_legacy_and_backend_files_unchanged_and_migrations_untouched():
    import hashlib
    from db import migrations
    assert [m[0] for m in migrations.MIGRATIONS] == [1, 2, 3, 4]
    for name in ("database.py", "sales_targets.py", "after_sales_db.py", "field_activities_db.py", "field_activities_page.py"):
        assert (ROOT / name).read_bytes() == (ROOT / "backups" / "legacy_files" / name).read_bytes(), name
    assert hashlib.sha256((ROOT / "legacy_app.py").read_bytes()).hexdigest() == (ROOT / "backups" / "legacy_files" / "legacy_app.py.sha256").read_text().split()[0]


# ---- runtime ---------------------------------------------------------------------------------------
def test_scenario_all_12_equipment_pages_run_in_integrated_app(run_app):
    """Expected: every equipment page renders with no exception or error on the original database."""
    res = run_app(f"""
        out = {{}}
        for name in {EQUIP_PAGES!r}:
            eq(name); out[name] = problems()
        print(json.dumps(out))
    """)
    assert res == {n: [] for n in EQUIP_PAGES}


def test_equipment_pages_show_original_data(run_app):
    """Expected: the integrated pages display the user's original records (not an empty copy)."""
    res = run_app("""
        name = db("select company_name from customers")[0][0]
        eq("Equipment Dashboard"); d = " ".join(m.value for m in at.markdown)
        eq("Customers & Leads"); c = " ".join(m.value for m in at.markdown)
        eq("Territory Overview"); t = " ".join(m.value for m in at.markdown)
        print(json.dumps({"dash_hero": "Executive overview" in d, "customer_listed": name in c, "territory_listed": "Kakinada" in t, "name": name}))
    """)
    assert res["dash_hero"] and res["customer_listed"] and res["territory_listed"], res


def test_scenario_pre_sales_engineer_adds_customer_in_integrated_app(run_app):
    """Expected: the original 'Save Customer' form writes a row through database.add_customer()."""
    res = run_app("""
        eq("Customers & Leads")
        names = {t.label: t for t in at.text_input}
        names["Customer / Company Name"].set_value("Integrated Test Co")
        names["Location"].set_value("Kakinada")
        [b for b in at.button if b.label == "Save Customer"][0].click().run()
        print(json.dumps({"problems": problems(), "rows": db("select company_name, location from customers where company_name='Integrated Test Co'")}))
    """)
    assert res["problems"] == [] and res["rows"] == [["Integrated Test Co", "Kakinada"]]


def test_roi_calculator_inputs_work(run_app):
    res = run_app("""
        eq("Productivity & ROI")
        n = len(at.number_input)
        if n:
            at.number_input[0].set_value(at.number_input[0].value + 1).run()
        print(json.dumps({"inputs": n, "problems": problems()}))
    """)
    assert res["inputs"] > 0 and res["problems"] == []


def test_recommendation_and_comparison_with_equipment_loaded(run_app):
    res = run_app("""
        import database
        database.initialize_database()
        for m, t in [("EX200", "Excavator"), ("EX300", "Excavator"), ("DT40", "Dump Truck")]:
            database.add_equipment("Acme", m, t, "Earthmoving", 20.0, 100.0, 1.0, 10.0, "test")
        eq("Equipment Recommendation"); a = problems()
        eq("Equipment Comparison")
        if at.multiselect:
            at.multiselect[0].set_value(at.multiselect[0].options[:2]).run()
        print(json.dumps({"rec": a, "cmp": problems(), "rows": db("select count(*) from equipment")[0][0]}))
    """)
    assert res == {"rec": [], "cmp": [], "rows": 3}


def test_demo_workspace_does_not_expose_or_touch_real_equipment_data(run_app):
    res = run_app("""
        at.sidebar.selectbox[0].set_value("demo").run()
        eq("Customers & Leads")
        page = " ".join(m.value for m in at.markdown)
        print(json.dumps({"explained": "Not available in the demonstration workspace" in page, "forms": len(at.text_input), "problems": problems()}))
    """)
    assert res == {"explained": True, "forms": 0, "problems": []}


def test_viewer_role_disables_every_save_button(run_app):
    res = run_app("""
        at.sidebar.selectbox[1].set_value("Viewer").run()
        out = {}
        for name in ["Customers & Leads", "Site Assessment", "Equipment Library", "Sales Pipeline", "After-Sales (AMC)", "Field Activities", "Territory Overview"]:
            eq(name)
            saves = [b for b in at.button if b.label.startswith("Save")]
            out[name] = [len(saves), all(b.disabled for b in saves), problems()]
        print(json.dumps(out))
    """)
    for name, (n, all_disabled, probs) in res.items():
        assert n >= 1 and all_disabled and probs == [], name


def test_analyst_save_buttons_are_enabled(run_app):
    res = run_app("""
        eq("Customers & Leads")
        saves = [b for b in at.button if b.label.startswith("Save")]
        print(json.dumps([len(saves), any(b.disabled for b in saves)]))
    """)
    assert res[0] >= 1 and res[1] is False


def test_navigation_has_two_sections_and_only_one_active_page(run_app):
    res = run_app("""
        labels = [r.label for r in at.sidebar.radio]
        eq("Site Assessment"); a = [at.sidebar.radio[0].value, at.sidebar.radio[1].value]
        at.sidebar.radio[0].set_value("Dashboard").run(); b = [at.sidebar.radio[0].value, at.sidebar.radio[1].value]
        print(json.dumps({"labels": labels, "after_eq": a, "after_ai": b, "problems": problems()}))
    """)
    assert res["labels"] == ["AI Adoption Platform", "Industrial Equipment Suite"]
    assert res["after_eq"] == [None, "Site Assessment"] and res["after_ai"] == ["Dashboard", None] and res["problems"] == []


def test_ai_platform_pages_still_work_next_to_equipment_suite(run_app):
    res = run_app("""
        eq("Equipment Dashboard")
        at.sidebar.radio[0].set_value("Opportunity Assessment").run(); a = problems()
        at.sidebar.radio[0].set_value("Human Decision Centre").run(); b = problems()
        print(json.dumps([a, b]))
    """)
    assert res == [[], []]


def test_legacy_app_still_runs_standalone(run_app):
    res = run_app("""
        la = AppTest.from_file(os.path.join(os.getcwd(), "legacy_app.py"), default_timeout=120).run()
        out = {}
        for p in la.sidebar.radio[0].options:
            la.sidebar.radio[0].set_value(p).run(); out[p] = [e.value for e in la.exception]
        print(json.dumps(out))
    """)
    assert len(res) == 12 and all(v == [] for v in res.values())


def test_real_project_database_untouched_by_these_tests():
    import hashlib
    assert hashlib.sha256((ROOT / "equipsales360.db").read_bytes()).hexdigest() == "22f0549ad15fdbc6923114147a6a931732bd9e8efab19b0e5e4733de61cc7b23"
