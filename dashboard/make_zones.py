"""Makes dashboard/zones.json: names and simplified outlines of the taxi zones.

Needs: pip install geopandas. Downloads about 1 MB.

Source: NYC Taxi and Limousine Commission, Taxi Zone Shapefile
https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page
"""

from pathlib import Path

import geopandas as gpd
import shapely

# GDAL reads the shapefile straight out of the online zip file.
URL = (
    "/vsizip//vsicurl/https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip"
    "/taxi_zones/taxi_zones.shp"
)
SMALLEST_DETAIL_FEET = 300

zones = gpd.read_file(URL).rename(columns={"LocationID": "zone_id"})
zones["geometry"] = shapely.coverage_simplify(zones.geometry.values, SMALLEST_DETAIL_FEET)
zones = zones.to_crs("EPSG:4326")
# Vega, which draws the map, wants outer rings clockwise, or it fills the outside.
zones["geometry"] = shapely.orient_polygons(
    shapely.set_precision(zones.geometry.values, 0.0001), exterior_cw=True
)

out = Path(__file__).with_name("zones.json")
out.write_text(zones[["zone_id", "zone", "borough", "geometry"]].to_json(), encoding="utf-8")
print(f"{len(zones)} zones, {out.stat().st_size // 1024} KB")
