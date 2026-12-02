"""Check/install the tiny control index using a private database-owner session.

Run from an existing Render shell. The URL is prompted without echo; never put
owner credentials in runtime environment variables or command history.
"""
import argparse
import getpass
import json
import sys
from pathlib import Path
import psycopg

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from services.demo.catalog_index import inspect,install


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    url=getpass.getpass('Internal database-owner URL (hidden): ')
    try:
        with psycopg.connect(url,autocommit=True,connect_timeout=5,
                options='-c statement_timeout=120000 -c lock_timeout=2000 -c maintenance_work_mem=16384') as c:
            if c.execute('SELECT current_database()').fetchone()[0] not in ('pocket_staging','pocket_test'):
                raise ValueError('Unexpected database')
            print(json.dumps(install(c) if args.apply else inspect(c)))
    except Exception as exc:
        # Connection exceptions can include credentials; disclose only the type.
        print(json.dumps(dict(state='failed',error_type=type(exc).__name__)))
        return 1
    finally:url=None
    return 0


if __name__=='__main__':raise SystemExit(main())
