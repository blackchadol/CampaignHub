"""Explicit PostgreSQL initialization. No MySQL connection and no runtime DDL."""
import argparse

from pg_tools import admin_connection, install


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--init', action='store_true', required=True,
                        help='Initialize an EMPTY campaign schema as campaign_owner')
    parser.add_argument('--seed', action='store_true', help='Add fictional demo data; never use for a real import')
    args = parser.parse_args()
    connection = admin_connection()
    try:
        install(connection, seed=args.seed)
    finally:
        connection.close()
    print('PostgreSQL schema initialized. Application credentials and MySQL data were not modified.')
