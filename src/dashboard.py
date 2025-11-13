import streamlit as st
import pandas as pd
import sqlite3

st.set_page_config(page_title="Dynamic Outdoor AQI Dashboard", layout="wide")
st.title("🌤️ Dynamic Outdoor AQI Dashboard")

DB = "./data/aqi_data.db"
conn = sqlite3.connect(DB, check_same_thread=False)

try:
    df = pd.read_sql_query("SELECT * FROM aqi_data ORDER BY timestamp DESC", conn)
except Exception as e:
    st.error(f"Database query failed: {e}")
    df = pd.DataFrame()  # empty dataframe to avoid further errors

df = pd.read_sql_query("SELECT * FROM aqi_data ORDER BY timestamp DESC", conn)
conn.close()

if df.empty:
    st.info("No data yet. Run main.py to fetch data.")
else:
    regions = df['region'].unique()
    for region in regions:
        st.subheader(f"📍 {region}")
        region_df = df[df['region'] == region].sort_values('timestamp')
        # Show table
        st.dataframe(region_df[['location', 'timestamp', 'pm25', 'pm10', 'no2', 'co2', 'aqi']].tail(10))
        # Plot chart
        numeric_cols = ['pm25', 'pm10', 'no2', 'co2', 'aqi']
        available_cols = [c for c in numeric_cols if c in region_df.columns]
        if available_cols:
            st.line_chart(region_df.set_index('timestamp')[available_cols])
