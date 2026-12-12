
import sys
import os
from pathlib import Path
from getpass import getpass

# Locate Step 3 configuration without running any Step 3 scripts
step3_path = Path(__file__).resolve().parent
sys.path.insert(0, str(step3_path))

# Set database username and request password securely
os.environ["AIR_QUALITY_DB_USER"] = "postgres"
os.environ["AIR_QUALITY_DB_PASSWORD"] = getpass(
    "Enter PostgreSQL password: "
)

from db_config import get_db_config
import psycopg2

# Connect to PostgreSQL
conn = psycopg2.connect(**get_db_config())

# Enforce read-only mode
conn.set_session(readonly=True, autocommit=False)

try:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                current_database(),
                current_user,
                current_setting('transaction_read_only');
        """)

        result = cur.fetchone()

        print("\nDATABASE CONNECTION SUCCESSFUL")
        print("Database:", result[0])
        print("User:", result[1])
        print("Read-only mode:", result[2])

finally:
    conn.rollback()
    conn.close()
    print("\nConnection closed safely.")
