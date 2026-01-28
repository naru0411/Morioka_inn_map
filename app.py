import streamlit as st
import pandas as pd
import folium
from streamlit_folium import st_folium
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
import os
import time

# --- 設定 ---
CSV_PATH = r"E:\Morioka_inn_map\032018_ryokan_202512.csv"
CACHE_PATH = r"E:\Morioka_inn_map\geocoded_cache.csv"
MORIOKA_STATION = [39.7015, 141.1374]

st.set_page_config(page_title="盛岡市旅館マップ", layout="wide")

st.title("盛岡市旅館マップ")

# --- データ読み込み関数 ---
@st.cache_data
def load_data(path):
    df = pd.read_csv(path, encoding="utf-8")
    return df

# --- ジオコーディング関数 (キャッシュ付き) ---
def get_geocoded_df(df):
    # キャッシュの読み込み
    if os.path.exists(CACHE_PATH):
        cache_df = pd.read_csv(CACHE_PATH)
        # 元のデータとキャッシュをマージ（所在地をキーにする）
        df = pd.merge(df, cache_df[['所在地', 'latitude', 'longitude']], on='所在地', how='left')
    else:
        df['latitude'] = None
        df['longitude'] = None

    # 座標が未取得のデータを抽出
    missing_coords = df[df['latitude'].isnull() | df['longitude'].isnull()]

    if not missing_coords.empty:
        st.info(f"新規住所 {len(missing_coords)} 件の座標を取得中... (API制限のため時間がかかる場合があります)")
        
        geolocator = Nominatim(user_agent="morioka_inn_map_app")
        geocode = RateLimiter(geolocator.geocode, min_delay_seconds=1)
        
        # 進行状況バーを表示
        progress_bar = st.progress(0)
        
        for idx, row in missing_coords.iterrows():
            address = row['所在地']
            # 「盛岡市」が含まれていない場合は補完（精度向上のため）
            full_address = address if "盛岡市" in address else f"岩手県盛岡市 {address}"
            
            try:
                location = geocode(full_address)
                if location:
                    df.at[idx, 'latitude'] = location.latitude
                    df.at[idx, 'longitude'] = location.longitude
            except Exception as e:
                st.warning(f"座標取得エラー: {address} ({e})")
            
            # 進行状況更新
            progress_bar.progress((list(missing_coords.index).index(idx) + 1) / len(missing_coords))

        # キャッシュの保存
        df[['所在地', 'latitude', 'longitude']].dropna().drop_duplicates().to_csv(CACHE_PATH, index=False)
        st.success("座標の取得とキャッシュの保存が完了しました。")

    return df

# --- メイン処理 ---
try:
    df = load_data(CSV_PATH)
    df_geocoded = get_geocoded_df(df)

    # --- サイドバーの設定 ---
    st.sidebar.header("検索・フィルタ")
    search_query = st.sidebar.text_input("施設名称で検索", "")

    # フィルタリング
    filtered_df = df_geocoded.copy()
    if search_query:
        filtered_df = filtered_df[filtered_df['施設名称'].str.contains(search_query, na=False, case=False)]

    st.sidebar.subheader(f"施設一覧 ({len(filtered_df)}件)")
    # リスト表示
    for idx, row in filtered_df.iterrows():
        st.sidebar.write(f"**{row['施設名称']}**")
        st.sidebar.write(f"📞 {row['施設電話番号'] if pd.notnull(row['施設電話番号']) else '不明'}")
        st.sidebar.write(f"📍 {row['所在地']}")
        st.sidebar.divider()

    # --- 地図の作成 ---
    m = folium.Map(location=MORIOKA_STATION, zoom_start=14)

    # マーカーの追加
    for idx, row in filtered_df.dropna(subset=['latitude', 'longitude']).iterrows():
        name = row['施設名称']
        phone = row['施設電話番号'] if pd.notnull(row['施設電話番号']) else "不明"
        
        popup_html = f"""
        <div style="font-family: sans-serif;">
            <h4>{name}</h4>
            <p><b>電話番号:</b> {phone}</p>
            <p><b>住所:</b> {row['所在地']}</p>
        </div>
        """
        
        folium.Marker(
            location=[row['latitude'], row['longitude']],
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=name
        ).add_to(m)

    # 地図の表示
    st_folium(m, width="100%", height=600)

except Exception as e:
    st.error(f"エラーが発生しました: {e}")
    st.write("CSVファイルが正しい場所にあるか確認してください。")
