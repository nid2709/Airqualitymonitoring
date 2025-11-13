# src/dashboard.py
import streamlit as st
import pandas as pd
import sqlite3

st.set_page_config(page_title="Outdoor AQI Dashboard", layout="wide")
st.title("Outdoor AQI Dashboard (Demo)")

DB = "./data/aqi_data.db"

conn = sqlite3.connect(DB, check_same_thread=False)

df = pd.read_sql_query("SELECT * FROM aqi_data ORDER BY timestamp DESC LIMIT 200", conn)
if df.empty:
    st.info("No data in DB yet. Run `python3 src/main.py` to populate sample data.")
else:
    st.subheader("Latest readings")
    st.dataframe(df)
    st.subheader("AQI trend (last entries)")
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.sort_values('timestamp')
    st.line_chart(df.set_index('timestamp')[['pm25', 'aqi']])
