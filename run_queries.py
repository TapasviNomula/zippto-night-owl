import sqlite3
import pandas as pd

db = sqlite3.connect(":memory:")

# Load the files into SQL tables
tables = {
    "raw": "data/raw/orders.csv",
    "orders": "data/clean/orders_clean.csv",
    "stores": "data/raw/stores.csv",
    "rider_cost": "data/raw/cost_rider_by_hour.csv",
    "experiment": "data/raw/experiment_assignment.csv",
}
for name, path in tables.items():
    pd.read_csv(path).to_sql(name, db, index=False)

# v = orders since launch, with night/day label
db.execute("""
CREATE VIEW v AS
SELECT *,
       CAST(substr(created_ist, 12, 2) AS INTEGER) AS hour,
       CAST(substr(created_ist, 12, 2) AS INTEGER) < 4 AS is_night,
       CASE WHEN CAST(substr(created_ist, 12, 2) AS INTEGER) < 4
            THEN 'night' ELSE 'day' END AS period
FROM orders
WHERE created_ist >= '2026-09-28'
""")

# Run every query in queries.sql and save the answer table
report = ["# Answers to the 12 business questions", ""]
for block in open("queries.sql", encoding="utf-8").read().split("-- Q")[1:]:
    title, query = block.split("\n", 1)
    result = pd.read_sql(query, db)
    print("\nQ" + title)
    print(result.to_string(index=False))
    report += ["## Q" + title, "", "```", result.to_string(index=False), "```",
               "", "```sql", query.strip(), "```", ""]

open("answers.md", "w", encoding="utf-8").write("\n".join(report))
print("\nSaved answers.md")
