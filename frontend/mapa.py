import pandas as pd
import geopandas as gpd

df = pd.read_parquet("../parquet/df_completo_2025.parquet")

df = df.dropna(subset=["lat", "lon"])

gdf = gpd.GeoDataFrame(
    df,
    geometry=gpd.points_from_xy(df["lon"], df["lat"]),
    crs="EPSG:4326"
)

gdf = gdf[[
    "buyer_name",
    "supplier_name",
    "award_amount",
    "award_date",
    "procurement_type",
    "unit_name",
    "geometry"
]]

gdf.to_file(
    "peru_awards.geojson",
    driver="GeoJSON"
)