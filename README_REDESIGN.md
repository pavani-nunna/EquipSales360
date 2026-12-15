# EquipSales360 — Complete UI/UX Redesign

All 12 modules share one premium industrial-enterprise design system
(`ui_theme.py`): navy sidebar with orange active indicator, light workspace,
white KPI/record cards, status pills, CSS charts, structured forms and tables.

## Run (Windows / VS Code)
1. Extract this ZIP and open the `EquipSales360` folder in VS Code.
2. Open a terminal and run: `pip install -r requirements.txt`
3. Start the app: `python -m streamlit run app.py`
4. Open the local URL shown (usually http://localhost:8501).

## What changed (presentation only)
- `ui_theme.py`  – rebuilt: design tokens, global CSS, reusable components.
- `app.py`       – display layers of all modules redesigned; forms regrouped into columns.
- `sales_targets.py` / `field_activities_page.py` – display code restyled only.
- New: State/District filters (Territory Intelligence) and CSV export (Reports > Export Data).

## Preserved unchanged
- `database.py`, `after_sales_db.py`, `field_activities_db.py`, `equipsales360.db`, `.streamlit/config.toml` (byte-identical).
- All SQL, calculations, form names, widget keys, labels, validation and navigation.
