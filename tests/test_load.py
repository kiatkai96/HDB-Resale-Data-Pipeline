import duckdb

from ingestion.ingest import load

CSV = (
    'month,town,flat_type,block,street_name,storey_range,floor_area_sqm,'
    'flat_model,lease_commence_date,remaining_lease,resale_price\n'
    '2023-01,TAMPINES,4 ROOM,1,TEST ST,01 TO 03,90,Model A,1990,66 years 01 month,500000\n'
    '2023-02,BEDOK,3 ROOM,2,TEST AVE,04 TO 06,65,Improved,1985,61 years 02 months,350000\n'
)


def test_reload_does_not_duplicate(tmp_path):
    csv_path = tmp_path / 'resale_2017_onwards.csv'
    csv_path.write_text(CSV)
    db_path = str(tmp_path / 'test.duckdb')

    assert load(csv_path, db_path) == 2
    assert load(csv_path, db_path) == 2

    con = duckdb.connect(db_path, read_only=True)
    assert con.execute('select count(*) from raw.hdb_resale').fetchone()[0] == 2