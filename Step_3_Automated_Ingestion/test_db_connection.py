# STEP 3 - PostgreSQL Connection Test
# Purpose: Verify Python can connect to the Step 2 database.

import sys

import psycopg

from db_config import get_db_config



def test_connection():

    print("STEP 3 - PostgreSQL Connection Test")
    print("=" * 45)


    try:
        with psycopg.connect(
            **get_db_config(),
            connect_timeout=5
        ) as connection:

            print("Database connection successful!")

            with connection.cursor() as cursor:

                cursor.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_type = 'BASE TABLE'
                    ORDER BY table_name;
                """)

                tables = cursor.fetchall()

                print(f"\nTotal tables: {len(tables)}")

                for table in tables:
                    print(f"- {table[0]}")

    except psycopg.Error as error:
        print(f"Database connection failed: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    test_connection()
    