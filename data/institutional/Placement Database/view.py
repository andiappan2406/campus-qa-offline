import sqlite3

db = sqlite3.connect("placement.db")
for row in db.execute("SELECT company_name, role_title, ctc_min_lpa, ctc_max_lpa FROM v_role_overview LIMIT 10"):
    print(row)

