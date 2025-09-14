# Streamlit + H3 geospatial app for city community projects (H3 v4, string API)
# -----------------------------------------------------------------------------
# - Upload CSV/Excel with columns:
#   [ID, cost, votes, name, selected, latitude, longitude,
#    category1, category2, category3, target1, target2, target3, target4, target5]
# - Marker layer: one marker per project with rich popup
# - H3 hex layer: choose resolution, color by aggregate (count/votes/cost)
# - Filters for selection, categories, targets, and numeric ranges
# - Export current folium map to HTML
#
# Run:
#   pip install -r requirements.txt
#   streamlit run app.py

import io
import math
from typing import List, Dict, Any

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium
import folium
from folium.plugins import MarkerCluster

# Use the **H3 v4 string API** exclusively (no ints!)
import h3.api.basic_str as h3


# ---------- UI CONFIG ----------
st.set_page_config(page_title="Community Projects H3 Map", layout="wide")
st.title("🗺️ Community Projects — H3 Geospatial Explorer (v4)")

with st.expander("📄 Expected Data Schema", expanded=False):
    st.markdown(
        """
        **Required columns** (case-sensitive):
        - `ID` *(string or int)*
        - `cost` *(numeric)*
        - `votes` *(numeric)*
        - `name` *(string)*
        - `selected` *(bool or 'true'/'false'/'yes'/'no')*
        - `latitude`, `longitude` *(decimal degrees)*
        - `category1`, `category2`, `category3` *(strings; can be blank)*
        - `target1` … `target5` *(strings; can be blank)*
        """
    )

# ---------- FILE INPUT ----------
uploaded = st.file_uploader("Upload your projects file (CSV or Excel)", type=["csv", "xlsx", "xls"])
example_btn = st.button("Load tiny example dataset")

def load_example_df() -> pd.DataFrame:
    data = [
        {"ID": "P-001","cost": 250000,"votes": 412,"name": "Playground Renewal","selected": True,
         "latitude": 40.7128,"longitude": -74.0060,"category1": "Parks","category2": "Youth","category3": "",
         "target1": "Kids","target2": "Families","target3": "", "target4": "", "target5": ""},
        {"ID": "P-002","cost": 90000,"votes": 280,"name": "Street Trees","selected": False,
         "latitude": 40.7306,"longitude": -73.9352,"category1": "Environment","category2": "Streets","category3": "",
         "target1": "All Residents","target2": "", "target3": "", "target4": "", "target5": ""},
        {"ID": "P-003","cost": 500000,"votes": 965,"name": "Library Renovation","selected": True,
         "latitude": 40.7580,"longitude": -73.9855,"category1": "Education","category2": "Facilities","category3": "",
         "target1": "Students","target2": "Seniors","target3": "", "target4": "", "target5": ""},
    ]
    return pd.DataFrame(data)

def read_table(file) -> pd.DataFrame:
    if file.name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(file)
    return pd.read_csv(file)

if example_btn:
    df = load_example_df()
elif uploaded:
    df = read_table(uploaded)
else:
    df = None

required_cols = [
    "ID","cost","votes","name","selected","latitude","longitude",
    "category1","category2","category3","target1","target2","target3","target4","target5"
]

if df is None:
    st.info("Upload a file or click **Load tiny example dataset** to continue.")
    st.stop()

# ---------- CLEAN / VALIDATE ----------
missing = [c for c in required_cols if c not in df.columns]
if missing:
    st.error(f"Your file is missing required columns: {missing}")
    st.stop()

def to_bool(x):
    if isinstance(x, bool):
        return x
    if pd.isna(x):
        return False
    s = str(x).strip().lower()
    return s in {"true","1","yes","y","selected"}

df = df.copy()
df["selected"] = df["selected"].apply(to_bool)

# Coerce numerics and drop rows without coordinates
for col in ["cost","votes","latitude","longitude"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")
df = df.dropna(subset=["latitude","longitude"])

# ---------- SIDEBAR CONTROLS ----------
st.sidebar.header("Filters & Layers")

sel_filter = st.sidebar.multiselect(
    "Selected status", options=["Selected", "Not Selected"], default=["Selected","Not Selected"]
)

cat_values = pd.unique(
    pd.concat([df["category1"], df["category2"], df["category3"]], ignore_index=True).dropna()
)
cat_pick = st.sidebar.multiselect(
    "Categories (any of)", sorted([c for c in cat_values if str(c).strip()]), default=[]
)

tgt_values = pd.unique(
    pd.concat([df["target1"], df["target2"], df["target3"], df["target4"], df["target5"]], ignore_index=True).dropna()
)
tgt_pick = st.sidebar.multiselect(
    "Targets (any of)", sorted([t for t in tgt_values if str(t).strip()]), default=[]
)

min_votes = int(df["votes"].min(skipna=True)) if pd.notna(df["votes"]).any() else 0
max_votes = int(df["votes"].max(skipna=True)) if pd.notna(df["votes"]).any() else 0
votes_range = st.sidebar.slider("Votes range", min_votes, max_votes, (min_votes, max_votes))

min_cost = float(df["cost"].min(skipna=True)) if pd.notna(df["cost"]).any() else 0.0
max_cost = float(df["cost"].max(skipna=True)) if pd.notna(df["cost"]).any() else 0.0
cost_range = st.sidebar.slider("Cost range", int(min_cost), math.ceil(max_cost), (int(min_cost), math.ceil(max_cost)))

st.sidebar.markdown("---")
st.sidebar.subheader("H3 Hex Layer")
show_hex = st.sidebar.checkbox("Show H3 aggregation", value=True)
h3_res = st.sidebar.slider("H3 Resolution (hex size)", min_value=5, max_value=10, value=7)
agg_metric = st.sidebar.selectbox("Aggregate metric", ["count", "votes_sum", "votes_avg", "cost_sum", "cost_avg"], index=0)
hex_opacity = st.sidebar.slider("Hex fill opacity", 0.1, 1.0, 0.6)

st.sidebar.markdown("---")
st.sidebar.subheader("Markers")
show_markers = st.sidebar.checkbox("Show project markers", value=True)
cluster_markers = st.sidebar.checkbox("Cluster markers", value=True)

# ---------- APPLY FILTERS ----------
mask_sel = df["selected"].map(lambda b: "Selected" if b else "Not Selected").isin(sel_filter)

def any_in_row(row: pd.Series, values: List[str], cols: List[str]) -> bool:
    if not values:
        return True
    for c in cols:
        if pd.notna(row[c]) and str(row[c]) in values:
            return True
    return False

fdf = df[
    mask_sel &
    (df["votes"].between(votes_range[0], votes_range[1])) &
    (df["cost"].between(cost_range[0], cost_range[1]))
].copy()

if cat_pick:
    fdf = fdf[fdf.apply(lambda r: any_in_row(r, cat_pick, ["category1","category2","category3"]), axis=1)]
if tgt_pick:
    fdf = fdf[fdf.apply(lambda r: any_in_row(r, tgt_pick, ["target1","target2","target3","target4","target5"]), axis=1)]

# Coordinate sanity check (fail fast)
if not (fdf["latitude"].between(-90, 90).all() and fdf["longitude"].between(-180, 180).all()):
    st.error("Some rows have invalid latitude/longitude values. Please fix or filter them out.")
    st.stop()

st.caption(f"Showing **{len(fdf):,}** of **{len(df):,}** projects after filters.")

# ---------- MAP SETUP ----------
def start_location(d: pd.DataFrame):
    if len(d):
        return float(d["latitude"].median()), float(d["longitude"].median())
    return 40.0, -95.0  # fallback

center_lat, center_lon = start_location(fdf)
m = folium.Map(location=[center_lat, center_lon], zoom_start=11, tiles="cartodbpositron")

# ---------- H3 HEX LAYER (string API, robust to type issues) ----------
def build_hex_geojson(points_df: pd.DataFrame, res: int, metric: str) -> Dict[str, Any]:
    pts = points_df.copy()

    # Compute H3 cells as **strings**
    pts["h3"] = pts.apply(
        lambda r: h3.geo_to_h3(float(r["latitude"]), float(r["longitude"]), int(res)),
        axis=1
    )

    # Group & aggregate
    grp = pts.groupby("h3").agg(
        count=("ID","count"),
        votes_sum=("votes","sum"),
        votes_avg=("votes","mean"),
        cost_sum=("cost","sum"),
        cost_avg=("cost","mean"),
        lat=("latitude","mean"),
        lon=("longitude","mean"),
    ).reset_index()

    # Normalize chosen metric for color scale
    vals = grp[metric].fillna(0)
    vmin, vmax = float(vals.min()), float(vals.max())
    denom = (vmax - vmin) if vmax != vmin else 1.0
    grp["norm"] = (vals - vmin) / denom

    def color_from_norm(x: float) -> str:
        r = int(255 * x); g = 40; b = int(255 * (1 - x))
        return f"#{r:02x}{g:02x}{b:02x}"

    features_list = []
    for _, row in grp.iterrows():
        h = row["h3"]
        # Boundary in GeoJSON order (lon, lat); close the ring
        boundary = h3.h3_to_geo_boundary(h, geo_json=True)
        boundary = [list(coord) for coord in boundary]
        boundary.append(boundary[0])

        props = {
            "h3": h,
            "metric": metric,
            "value": float(row[metric]) if pd.notna(row[metric]) else 0.0,
            "count": int(row["count"]),
            "votes_sum": float(row["votes_sum"]),
            "votes_avg": float(row["votes_avg"]),
            "cost_sum": float(row["cost_sum"]),
            "cost_avg": float(row["cost_avg"]),
            "center_lat": float(row["lat"]),
            "center_lon": float(row["lon"]),
        }
        color = color_from_norm(float(row["norm"]))
        features_list.append({
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [boundary]},
            "properties": {**props, "fill": color, "stroke": "#333333"},
        })

    return {"type": "FeatureCollection", "features": features_list, "vmin": vmin, "vmax": vmax}

# ---------- MARKER POPUPS ----------
def project_popup(row: pd.Series) -> str:
    cats = ", ".join([str(c) for c in [row["category1"],row["category2"],row["category3"]]
                      if pd.notna(c) and str(c).strip()])
    tgts = ", ".join([str(t) for t in [row["target1"],row["target2"],row["target3"],row["target4"],row["target5"]]
                      if pd.notna(t) and str(t).strip()])

    html = f"""
    <div style="font-family: system-ui, -apple-system, Segoe UI, Roboto, Arial; width: 280px;">
      <h4 style="margin:0 0 6px 0;">{row['name']}</h4>
      <div><b>ID:</b> {row['ID']}</div>
      <div><b>Selected:</b> {"✅ Yes" if row['selected'] else "❌ No"}</div>
      <div><b>Votes:</b> {int(row['votes']) if pd.notna(row['votes']) else "—"}</div>
      <div><b>Cost:</b> ${float(row['cost']):,.0f}</div>
      <div><b>Categories:</b> {cats if cats else "—"}</div>
      <div><b>Targets:</b> {tgts if tgts else "—"}</div>
      <hr style="margin:6px 0;">
      <div style="font-size:12px; color:#666;">
        <b>Location:</b> {row['latitude']:.5f}, {row['longitude']:.5f}
      </div>
    </div>
    """
    return html

# ---------- ADD LAYERS ----------
if show_hex and len(fdf):
    gj = build_hex_geojson(fdf, h3_res, agg_metric)

    def style_fn(feat):
        return {
            "fillColor": feat["properties"]["fill"],
            "color": "#333333",
            "weight": 1,
            "fillOpacity": hex_opacity,
        }

    def highlight_fn(_):
        return {"weight": 2, "color": "#000000", "fillOpacity": min(1.0, hex_opacity + 0.15)}

    tooltip = folium.features.GeoJsonTooltip(
        fields=["h3","metric","value","count","votes_sum","votes_avg","cost_sum","cost_avg"],
        aliases=["H3","Metric","Value","Count","Votes (sum)","Votes (avg)","Cost (sum)","Cost (avg)"],
        localize=True,
        sticky=True,
        labels=True
    )

    folium.GeoJson(
        gj,
        name=f"H3 (r={h3_res}) — {agg_metric}",
        style_function=style_fn,
        highlight_function=highlight_fn,
        tooltip=tooltip,
    ).add_to(m)

if show_markers and len(fdf):
    if cluster_markers:
        cluster = MarkerCluster(name="Projects (clustered)", show=True)
        cluster.add_to(m)
    for _, r in fdf.iterrows():
        marker = folium.Marker(
            location=[float(r["latitude"]), float(r["longitude"])],
            tooltip=r["name"],
            popup=folium.Popup(project_popup(r), max_width=320),
            icon=folium.Icon(color="blue" if r["selected"] else "gray", icon="info-sign"),
        )
        if cluster_markers:
            marker.add_to(cluster)
        else:
            marker.add_to(m)

folium.LayerControl().add_to(m)

# ---------- MAP DISPLAY & EXPORT ----------
left, right = st.columns((4, 1), gap="large")
with left:
    st_folium(m, height=700, width=None)

with right:
    st.subheader("💾 Export")
    if st.button("Prepare HTML"):
        # Save to a bytes buffer
        m.save("community_projects_map.html")
        with open("community_projects_map.html", "rb") as f:
            map_bytes = f.read()
        st.download_button(
            "Download map HTML",
            data=map_bytes,
            file_name="community_projects_map.html",
            mime="text/html"
        )

    st.markdown("---")
    st.subheader("ℹ️ Notes")
    st.markdown(
        "- **H3 resolution** controls hex size: lower number = bigger hexes.\n"
        "- Change **Aggregate metric** to switch the hex color meaning (count/votes/cost).\n"
        "- Use **filters** to narrow what appears on the map and in the H3 layer.\n"
        "- This build uses the **H3 v4 string API** to avoid integer cell issues."
    )
