import logging
import os
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pandas as pd
import requests
from dotenv import load_dotenv
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

load_dotenv()
log = logging.getLogger(__name__)

API_BASE = os.getenv('DATA_GOV_API_BASE', 'https://api-open.data.gov.sg')
API_KEY = os.getenv('DATA_GOV_API_KEY') or None
DB_PATH = os.getenv('DUCKDB_PATH', 'data/hdb.duckdb')
DATASET_ID = 'd_8b84c4ee58e3cfc0ece0d773c8ca6abc'
CSV_PATH = Path('data/raw/resale_2017_onwards.csv')

COLUMNS = [
    'month', 'town', 'flat_type', 'block', 'street_name', 'storey_range',
    'floor_area_sqm', 'flat_model', 'lease_commence_date', 'remaining_lease', 'resale_price',
]


class Transient(Exception):
    # 429 = rate limited, 5xx = server error: worth retrying
    pass


retry_transient = retry(
    retry=retry_if_exception_type((Transient, requests.ConnectionError, requests.Timeout)),
    stop=stop_after_attempt(6),
    wait=wait_exponential(multiplier=2, min=2, max=60),
    reraise=True,
)


@retry_transient
def get_json(url: str) -> dict:
    headers = {'x-api-key': API_KEY} if API_KEY else {}
    resp = requests.get(url, headers=headers, timeout=30)
    if resp.status_code == 429 or resp.status_code >= 500:
        raise Transient(f'{resp.status_code} from {url}')
    resp.raise_for_status()
    return resp.json()


def get_download_url() -> str:
    base = f'{API_BASE}/v1/public/api/datasets/{DATASET_ID}'
    get_json(f'{base}/initiate-download')
    for _ in range(20):
        data = get_json(f'{base}/poll-download').get('data') or {}
        if data.get('url'):
            return data['url']
        time.sleep(3)
    raise TimeoutError('download was not ready after 20 polls')


@retry_transient
def download(dest: Path = CSV_PATH) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.tmp')
    with requests.get(get_download_url(), stream=True, timeout=120) as resp:
        if resp.status_code == 429 or resp.status_code >= 500:
            raise Transient(f'{resp.status_code} from file host')
        resp.raise_for_status()
        with open(tmp, 'wb') as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
    tmp.replace(dest)
    log.info('downloaded %s', dest)
    return dest


def load(csv_path: Path = CSV_PATH, db_path: str = DB_PATH) -> int:
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    df.columns = [c.strip().lower().replace(' ', '_') for c in df.columns]
    missing = set(COLUMNS) - set(df.columns)
    if missing:
        raise ValueError(f'missing columns: {sorted(missing)}')
    df = df[COLUMNS].copy()
    if df.empty:
        raise ValueError('source file has no rows')
    df['_source_file'] = csv_path.name
    df['_loaded_at'] = datetime.now(UTC).replace(tzinfo=None)
    df['_batch_id'] = uuid.uuid4().hex

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(db_path)
    try:
        con.execute('create schema if not exists raw')
        con.execute(
            '''create table if not exists raw.hdb_resale (
                month varchar, town varchar, flat_type varchar, block varchar,
                street_name varchar, storey_range varchar, floor_area_sqm varchar,
                flat_model varchar, lease_commence_date varchar, remaining_lease varchar,
                resale_price varchar, _source_file varchar, _loaded_at timestamp,
                _batch_id varchar)'''
        )
        cols = ', '.join(df.columns)
        con.execute('begin transaction')
        try:
            con.execute('delete from raw.hdb_resale where _source_file = ?', [csv_path.name])
            con.register('incoming', df)
            con.execute(f'insert into raw.hdb_resale ({cols}) select {cols} from incoming')
            con.unregister('incoming')
            con.execute('commit')
        except Exception:
            con.execute('rollback')
            raise
        rows = con.execute(
            'select count(*) from raw.hdb_resale where _source_file = ?', [csv_path.name]
        ).fetchone()[0]
    finally:
        con.close()
    log.info('loaded %d rows from %s', rows, csv_path.name)
    return rows


def main() -> None:
    logging.basicConfig(level='INFO', format='%(asctime)s %(levelname)s %(message)s')
    load(download())


if __name__ == '__main__':
    main()