import sys, os, tempfile
sys.path.insert(0, '/home/claude/build/EquipSales360_AI'); os.chdir('/home/claude/build/EquipSales360_AI')
from streamlit.testing.v1 import AppTest
d = tempfile.mkdtemp()
os.environ["EQUIPSALES_DB_OVERRIDE_DEMO"] = d + "/demo.db"; os.environ["EQUIPSALES_DB_OVERRIDE_MAIN"] = d + "/main.db"
pages = sys.argv[1:]
at = AppTest.from_file("/home/claude/build/EquipSales360_AI/app.py", default_timeout=90).run()
for ws in ("main", "demo"):
    at.sidebar.selectbox[0].set_value(ws)
    for pg in pages:
        at.sidebar.radio[0].set_value(pg).run()
        print(ws, pg, "exceptions:", [e.value for e in at.exception], "errors:", [e.value for e in at.error])
