# Mariners Harbor Houses — Footprint Cluster & Archetype Catalog

**Clustering Basis:** Dimensions (`L × W`, area), wing topology, roof profile (3D LoD2), verified story count, entrance pattern, and mathematical chirality (`pure_rotation_IoU` vs `mirrored_IoU`).  
**Mirroring Policy:** **0 negative-scale transforms** anywhere (`scale_xy = 1.0, scale_z = 1.0` strictly). Every cluster fits all member footprints via rigid 2D rotation at **`98.0% – 100.0%` IoU**.

| Cluster ID | Count | Rep Bldg / BIN | Stories & Height | Footprint (`L × W`, Area) | Wing Topology & Roof Profile | Min Pure-Rot IoU | Members |
|---|---:|---|---:|---|---|---:|---|
| `MH-3A` | **8** | `B01` (`5110007`) | 3 st (`10.25m`) | Twin-stairhall Z-cross (45.9m x 24.6m, ~535 m2); point-symmetric 180 deg, zero mirror variants | Flat parapet (~10.25m) + 2 brick stairhall bulkheads (+2.2m) + galvanized rooftop safety rail | `0.9800` | B01, B02, B03, B04, B12, B18, B19, B20 |
| `MH-6A` | **5** | `B05` (`5109114`) | 6 st (`19.15m`) | Asymmetric 3-zone stepped slab (41.75m x 12.55m, ~424 m2): Long Wing (-X), Core, Short Wing (+X); pure rigid rotation | Flat parapet (~19.15m North-of-Brabant) + 1 elevator/stair bulkhead (+4.5m) + galvanized rooftop safety rail | `0.9835` | B05, B07, B08, B10, B11 |
| `MH-6B` | **5** | `B13` (`5109989`) | 6 st (`16.85m`) | Asymmetric 3-zone stepped slab (41.75m x 12.55m, ~425 m2), identical plan to MH-6A with 16.85m facade height | Flat parapet (~16.85m South-of-Brabant) + 1 elevator/stair bulkhead (+4.6m) + galvanized rooftop safety rail | `0.9819` | B13, B14, B15, B16, B17 |
| `MH-3B` | **2** | `B21` (`5109131`) | 3 st (`10.15m`) | Extended-spine Z-cross (50.06m x 24.55m, ~565 m2; +2.1m N & S end stubs vs MH-3A) | Flat parapet (~10.15m) + 2 brick stairhall bulkheads (+2.2m) + galvanized rooftop safety rail | `0.9688` | B21, B22 |
| `MH-6C-DAYCARE` | **1** | `B06` (`5110121`) | 6 st (`19.35m`) | L/T hybrid (43.35m x 28.58m, 786.1 m2): 418 m2 6-story block + 368 m2 1-story Day Care wing | Hybrid 6-story residential slab (19.35m + 4.2m bulkhead) + 1-story NW Day Care wing (3.65m) | `1.0000` | B06 |
| `MH-6D-BOILER` | **1** | `B09` (`5109120`) | 6 st (`19.10m`) | T hybrid (41.78m x 25.97m, 648.5 m2): 425.5 m2 6-story block + 223 m2 1-story Boiler Plant wing | Hybrid 6-story residential slab (19.10m + 4.3m bulkhead) + 1-story SE Boiler wing (4.05m) + 22m brick chimney stack | `1.0000` | B09 |
