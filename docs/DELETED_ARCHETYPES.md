# Deleted archetypes

The archetypes on this page were deleted, with their pictures and animations. No map, script,
dialogue, treasure list or random map of the game used them.

**If you have maps of your own:** after the update, the server does not know these names any more.
Look for them in your maps first and choose other archetypes. For example, this
finds the lines that name an archetype, with `NAMES` as a file that has one name per line:

```sh
grep -rnxFf <(sed 's/^/arch /' NAMES) maps/
```

`REMOVED` in `tools/archetype_plurals.py` has all of these names in one list.

## Floors, walls and edges, December 2026

### Ground (108)

`desert.105`, `desert.106`, `desert.107`, `floor_black2c`, `floor_black2d`, `floor_bw2a`,
`floor_bw2b`, `floor_bw2c`, `floor_bw2d`, `floor_bw3`, `floor_cracked`, `floor_cracked10`,
`floor_cracked11`, `floor_cracked12`, `floor_cracked13`, `floor_cracked14`, `floor_cracked15`,
`floor_cracked2`, `floor_cracked3`, `floor_cracked4`, `floor_cracked5`, `floor_cracked6`,
`floor_cracked7`, `floor_cracked8`, `floor_cracked9`, `floor_dark1b`, `floor_flagstone1c`,
`floor_grey10`, `floor_grey2`, `floor_grey4`, `floor_grey8`, `floor_grey9a`, `floor_grey9b`,
`floor_grey9c`, `floor_grey9d`, `floor_ice2`, `floor_ice3`, `floor_ice4`, `floor_marble4b`,
`floor_marble4c`, `floor_marble4d`, `floor_marble4e`, `floor_marble4f`, `floor_marble5a`,
`floor_marble5b`, `floor_marble5c`, `floor_marble5d`, `floor_marble5e`, `floor_marble5f`,
`floor_marble6e`, `floor_parquet1a`, `floor_parquet1b`, `floor_parquet1d`, `floor_parquet1e`,
`floor_parquet1f`, `floor_parquet3a`, `floor_parquet3b`, `floor_parquet3c`, `floor_parquet3d`,
`floor_parquet3e`, `floor_parquet3f`, `floor_parquet3g`, `floor_parquet3h`, `floor_parquet3i`,
`floor_parquet3j`, `floor_stone2a`, `floor_stone2b`, `floor_stone2c`, `floor_white2b`,
`floor_white2e`, `floor_white2f`, `floor_white2g`, `floor_wood3c`, `floor_wood3d`, `floor_wood3e`,
`floor_wood4a`, `floor_wood4b`, `floor_wood4c`, `floor_wood_hole1`, `oil_pool`, `quicksilver_pool`,
`ship_floor_we_light_1`, `ship_floor_we_light_2`, `ship_floor_we_light_3`, `ship_floor_we_light_4`,
`snow5`, `snow6`, `snow_path.111`, `snow_path.131`, `snow_path_cross.101`, `snow_path_ne.101`,
`snow_path_nt.101`, `snow_path_nw.101`, `snow_path_se.101`, `snow_path_st.101`, `snow_path_sw.101`,
`snow_path_wide.111`, `snow_path_wide.112`, `snow_path_wide.131`, `snow_path_wide.132`,
`snow_path_wide_el.101`, `snow_path_wide_ne.111`, `snow_path_wide_nl.101`, `snow_path_wide_nw.111`,
`snow_path_wide_se.111`, `snow_path_wide_sl.101`, `snow_path_wide_sw.111`, `snow_path_wide_wl.101`

### Walls (73)

`fwall_brown1`, `fwall_grey2`, `fwall_pattern1`, `fwall_pattern10`, `fwall_pattern11`,
`fwall_pattern13`, `fwall_pattern14`, `fwall_pattern15`, `fwall_pattern16`, `fwall_pattern17`,
`fwall_pattern18`, `fwall_pattern19`, `fwall_pattern2`, `fwall_pattern3`, `fwall_pattern4`,
`fwall_pattern5`, `fwall_pattern6`, `fwall_pattern7`, `fwall_pattern8`, `fwall_pattern9`,
`fwall_sstone1a`, `fwall_sstone1b`, `fwall_sstone1c`, `wall_blue2.111`, `wall_blue2.131`,
`wall_blue2.141`, `wall_blue2.181`, `wall_blue2_w.111`, `wall_blue2_w.131`, `wall_cave2_e2`,
`wall_cave2_m1`, `wall_cave2_sw2`, `wall_dark1.141`, `wall_dark1.181`, `wall_dark1_w.1`,
`wall_dark1_w.3`, `wall_dark1a.111`, `wall_dark1a.131`, `wall_dark1b.111`, `wall_dark1b.131`,
`wall_fortified_high_4.171`, `wall_fortified_low_1.131`, `wall_fortified_low_1.151`,
`wall_fortified_low_12.111`, `wall_fortified_low_12.171`, `wall_fortified_low_2.131`,
`wall_fortified_low_2.151`, `wall_fortified_low_3.131`, `wall_fortified_low_3.151`,
`wall_fortified_low_34.111`, `wall_fortified_low_34.171`, `wall_fortified_low_4.131`,
`wall_fortified_low_4.151`, `wall_fortified_spec.171`, `wall_fstone_corner.101`, `wall_palace2_00`,
`wall_palace2_01`, `wall_palace2_02`, `wall_palace2_03`, `wall_palace2_04`, `wall_palace2_05`,
`wall_palace2_06`, `wall_palace2_07`, `wall_palace2_08`, `wall_palace2_09`, `wall_palace2_10`,
`wall_palace2_11`, `wall_palace2_12`, `wall_palace2_13`, `wall_palace2_14`, `wall_palace_05`,
`wall_palace_08`, `wall_pattern2_w.111`

### Lava and edges of water (12)

`lava`, `lava_fmask`, `lava_fmask2`, `lava_fmask3`, `lava_fmask4`, `lava_fmask5`, `lava_fmask6`,
`lava_fmask7`, `lava_fmask8`, `water_dk3_m`, `water_dk4_m`, `water_dk5_m`

### Others (9)

`cardinal_giant_a`, `cardinal_giant_d`, `earth_m21`, `earth_m22`, `fwall_ice_transparent`,
`fwall_lava1g`, `fwall_lava1h`, `grass_leafm11`, `grass_leafm9`

## Plants, December 2026 (23)

`cactus`, `cactus6`, `cactus7`, `cactus8`, `cactus9`, `cactus10`, `cactus11`, `cactus12`,
`cactus13`, `tree30`, `tree_a_09`, `tree_a_10`, `tree_a_11`, `tree_a_12`, `tree_a_13`, `tree_a_14`,
`tree_a_15`, `tree_a_16`, `tree_big5_winter`, `tree_big6`, `tree_big8`, `tree_big8b`, `tree_huge3`
