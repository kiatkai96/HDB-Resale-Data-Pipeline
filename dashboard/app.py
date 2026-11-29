import os

import duckdb
import pandas as pd
import streamlit as st

DB_PATH = os.getenv('DUCKDB_PATH', 'data/hdb.duckdb')

st.set_page_config(page_title='HDB resale prices')

if not os.path.exists(DB_PATH):
    st.error(f'Database not found at {DB_PATH}. Run the pipeline first.')
    st.stop()


@st.cache_data(ttl=600)
def load_mart() -> pd.DataFrame:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        return con.execute('select * from main.mart_price_per_sqm_by_town_type_year').df()
    finally:
        con.close()


prices = load_mart()

st.title('Singapore HDB resale prices')

flat_types = sorted(prices['flat_type'].unique())
default_index = flat_types.index('4 ROOM') if '4 ROOM' in flat_types else 0
flat_type = st.selectbox('Flat type', flat_types, index=default_index)

town_options = sorted(prices['town'].unique())
towns = st.multiselect('Towns', town_options, default=town_options[:3])

subset = prices[(prices['flat_type'] == flat_type) & prices['town'].isin(towns)]
if subset.empty:
    st.info('Pick at least one town.')
else:
    st.line_chart(
        subset.pivot(index='transaction_year', columns='town', values='median_price_per_sqm')
    )

st.caption('Median resale price per sqm in SGD. Source: HDB via data.gov.sg.')