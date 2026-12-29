# display_shapes.json.gz: what the plan pages draw (#153)

DISPLAY ONLY: nothing that measures contiguity (M1), area, dollars or a ZIP's state may read it. Made by

    python tools/maps/display_shapes.py --public $TD_REPO/data/public

from the Census 2020 cartographic boundary files, 1:500,000 (the ZCTA one is published for 2020 only):

- https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_zcta520_500k.zip, sha256 `c69a4ede8aebebfc7ed3a98a9075c6aaa1b75d514a129bc5c662fd806d2f3d17`
- https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_state_500k.zip, sha256 `dcc877984a3e4d59c1ee8d068b6681517c545e0c1827b7e78a7c2c7cbb167da6`

33,300 CONUS ZCTAs, 49 states with DC. Simplified together: 50 m, and 350 m between ZCTAs of 50 km2 or more; rounded to 1/10,000 degree.
State land in no ZCTA is in one of the same state. A state's area is within 0.01% of the source's (the most: RI).
