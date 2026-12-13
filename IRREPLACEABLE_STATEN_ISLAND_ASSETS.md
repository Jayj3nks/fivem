# Project Atlas — Irreplaceable Staten Island Standout Buildings & Props Catalog

**Machine-Readable GIS Catalog:** `C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\irreplaceable_assets_catalog.json` (`141` NYC LPC landmarks, `4` NYPD precincts, `21` FDNY sites, `24` hospital/medical entries, all converted to exact Project Atlas FiveM `(X, Y)` coordinates)  
**Purpose:** Identify every landmark building, regional architectural vernacular, infrastructure silhouette, and NYC streetscape prop that **GTA V (Los Santos / Southern California)** cannot substitute credibly — so procedural generation, Blender automation, and artist effort focus strictly on what makes Staten Island unmistakably NYC's Fifth Borough.

---

## 0. Already Built in Project Atlas (Do Not Duplicate)

| Group | Count | Resource / Location | Status |
| :--- | :---: | :--- | :--- |
| **Polymorph Hero Landmarks** | `4` | `si_mlo_st_george_terminal`, `si_ferry_gangways`, `si_ollis_ferry`, `si_mlo_staten_island_mall` | Built in `staten-island-fivem` `[world]` |
| **St. George Civic Core (`atlas-stgeorge`)** | `6` BINs | `10`, `18`, `100` Richmond Terrace; `26`/`54` Central Ave; `130` Stuyvesant Pl | Built & staged (`atlas_stgeorge`) |
| **Curtis High School Campus (`atlas-curtis`)** | `3` BINs | `105` Hamilton Ave (1904/1924/1937/1961 Collegiate Gothic + Warriors Field + 20-room MLO) | Built & staged (`atlas_curtis`) |
| **8 NYCHA Developments (`03`–`07`)** | `61` BINs | Stapleton (`6`), Richmond Terrace (`6`), Cassidy-Lafayette (`3` physical / `4` rows), Mariners Harbor (`22`), South Beach (`8`), Berry (`8`), New Lane (`1`), Todt Hill (`7`) | Built & staged (`atlas_stapleton`, `atlas_richmond`, `atlas_mariners`, `atlas_southbeach_houses`, `atlas_berry_houses`, `atlas_new_lane`, `atlas_todthill`) |
| **North Shore Corridors (`atlas-environment`)** | Wave 1 | Utility poles, overhead wires, NYC STOP/Speed-25/street-name signs, St. George shore apron, seam bridges | Built & staged (`atlas_environment`) |

---

## 1. Tier 1 — Mega-Infrastructure & Skyline Silhouettes (Zero GTA Equivalent)

These define Staten Island's horizon from every approach; GTA's suspension bridge (`La Puerta`) and LA rail props cannot substitute for them.

| Asset / Structure | Location / FiveM `(X, Y)` | Owning Zone | Why GTA V Cannot Substitute |
| :--- | :--- | :--- | :--- |
| **Verrazzano-Narrows Bridge** *(double-deck suspension, 211 m steel Art Deco towers, Fort Wadsworth anchorages)* | East Shore (`~8400, 3600`) | `atlas-southbeach` / `atlas-environment` | Iconic twin-tower 2-level blue-gray steel silhouette visible across the entire East & North Shore; GTA's small yellow/red bridge looks completely wrong |
| **Bayonne Bridge** *(raised steel through-arch spanning Kill Van Kull)* | Port Richmond (`~1350, 7400`) | `atlas-richmond` / `atlas-mariners` | Signature parabolic steel arch towering over Mariners Harbor & Port Richmond |
| **Goethals Bridge (Twin Cable-Stayed Spans)** | Howland Hook / Gulf Ave (`~-4300, 5600`) | `atlas-mariners` | Modern twin-pylon white cable-stayed highway gateway to NJ |
| **Outerbridge Crossing** *(steel cantilever truss)* | Charleston / Tottenville (`~-7450, -5700`) | `atlas-mariners` | Distinct riveted industrial steel cantilever span at the South Shore tip |
| **Staten Island Railway (SIR) — 21 Stations + Elevated Viaducts + R211S Cars** | St. George → Tottenville corridor (`22.5 km`) | `atlas-environment` | Elevated open-cut concrete/steel commuter rail with green NYC iron canopies, yellow tactile platform edges, MetroCard/OMNY turnstiles at St. George & Tompkinsville, and stainless-steel blue-stripe MTA railcars |
| **Empire Outlets & SIUH Community Park (Staten Island Ballpark)** | St. George Waterfront (`~6650, 7950` & `~6550, 8100`) | `atlas-stgeorge` | Multi-tier waterfront concrete/glass open-air outlet plaza & harbor-facing minor-league stadium right beside the Ferry Terminal |
| **St. George Theatre** *(1929 Spanish/Italian Baroque movie palace + vertical lit marquee)* | `35 Hyatt St` (`~6540, 7610`) | `atlas-stgeorge` | Unmistakable St. George nightlife focal point & glowing vertical marquee |
| **Staten Island September 11 Memorial ("Postcards")** | North Shore Esplanade (`~6680, 7960`) | `atlas-stgeorge` | Twin white sculpted wing walls framing Lower Manhattan across the harbor |
| **Bay Street Landing & Pier 1 / Homeport Waterfront Warehouses** | `80–90 Bay St Landing` (`BIN 5089353/5089354`, `42.8 m` historic industrial lofts) | `atlas-stgeorge` / `atlas-stapleton` | Red-brick maritime warehouse lofts & deep-water piers with harbor pilings |
| **Freshkills Park Mounds, Methane Flare Towers & Arthur Kill Ship Graveyard** | West Shore (`~-3900, 2000` & `~-5300, -1500`) | `atlas-mariners` | Unique West Shore industrial skyline (tank farms, Arthur Kill power plant stacks `53–64 m` tall `BINs 5156898/5156913/5154517`, rusted tugboat hulks) |

---

## 2. Tier 2 — Irreplaceable Civic, Emergency, Medical & Historic Landmarks

Exact coordinates pulled from NYC Facilities DB (`ji82-xba5`) and NYC LPC Individual Landmarks (`buis-pvji`, `141` sites on Staten Island).

### A. NYPD Precincts (High RP Priority — All 4 Unique)
| Precinct | Address | FiveM `(X, Y)` | Worktree | Architectural Signature |
| :--- | :--- | :---: | :--- | :--- |
| **NYPD 120th Precinct** *(NYC LPC Landmark)* | `78 Richmond Terrace` | `(6446.8, 7882.6)` | `atlas-stgeorge` | 1923 red-brick & limestone Neo-Renaissance precinct with arched entry & blue NYPD globe lamps |
| **NYPD 121st Precinct** | `970 Richmond Avenue` | `(239.8, 5552.3)` | `atlas-mariners` | 2013 contemporary glass/metal/masonry precinct with solar-canopy lot |
| **NYPD 122nd Precinct** | `2320 Hylan Boulevard` | `(4070.6, 15.9)` | `atlas-southbeach` | Mid-century civic brick precinct anchoring New Dorp / Hylan Blvd |
| **NYPD 123rd Precinct** *(NYC LPC Landmark)* | `116 Main Street` | `(-8191.3, -6844.8)` | `atlas-mariners` | 1914 historic Italian Renaissance brick precinct in Tottenville |

### B. FDNY Firehouses (`18` Active Stations + Rescue 5 + Marine 9)
GTA's tan stucco Los Santos fire stations break NYC immersion immediately. Create **2–3 reusable NYC red-brick / terracotta / mid-century glazed-brick FDNY station archetypes** with signature red apparatus bay doors, gold-leaf transoms, and brass firepoles, plus bespoke hero builds for:
- **Division 8 / Engine 160 / Rescue 5** (`1850 Clove Rd`, FiveM `5449.0, 3736.7`, `atlas-todthill`)
- **Engine 153 / Ladder 77** (`74 Broad St`, FiveM `6429.3, 5695.8`, `atlas-stapleton`)
- **Engine 155 / Ladder 78** (`14 Brighton Ave`, FiveM `5578.2, 7093.4`, `atlas-richmond`)
- **Marine 9** (`St. George Ferry / 305 Front St`, FiveM `6860.1, 7806.0` & `6873.1, 6247.7`)
- **Engine 151 / Ladder 76** (`7219 Amboy Rd`, Tottenville, FiveM `-7252.2, -6739.6`)

### C. Major Hospitals & Medical Campuses (High RP Priority)
| Hospital | Address | FiveM `(X, Y)` | Scale / Signature |
| :--- | :--- | :---: | :--- |
| **Staten Island University Hospital — North** | `475 Seaview Avenue` (`BIN 5049717`) | `(5715.0, 1231.8)` | `16,894 m²` footprint, `34.0 m` multi-wing medical tower + ER ambulance bay & helipad |
| **Richmond University Medical Center (RUMC)** | `355 Bard Avenue` (`BIN 5106523`) | `(4050.7, 6890.5)` | `11,892 m²`, `33.5 m` brick multi-wing West Brighton medical campus |
| **South Beach Psychiatric Center** | `777 Seaview Avenue` | `(6350.5, 1025.4)` | Brutalist multi-building waterfront complex |
| **SIUH — South (Prince's Bay)** | `375 Seguine Avenue` | `(-4600, -5200)` | South Shore hospital wing & ER drive |

### D. Flagship Historic, Cultural & Educational Landmarks (from `141` NYC LPC Sites)
- **Snug Harbor Cultural Center & Botanical Garden** (`1000 Richmond Terrace`, West Brighton) — Iconic row of 1830s **Greek Revival marble temple-front buildings** (Temple Row + Music Hall + Chinese Scholar's Garden + cast-iron perimeter fence). Zero GTA equivalent.
- **Fort Wadsworth & Battery Weed** (under Verrazzano-Narrows Bridge) — 19th-century granite coastal casemate fort & lighthouse overlooking the Narrows.
- **Historic Richmond Town** (`441 Clarke Ave`) — 17th–19th century Dutch colonial stone/shingle village, Voorlezer's House (1695), Third County Courthouse.
- **Conference House (Billopp House)** (`7455 Hylan Blvd`, Tottenville) — 1680 fieldstone manor at NYC's southernmost tip.
- **Alice Austen House** (`2 Hylan Blvd`, Rosebank) — Victorian Gothic cottage overlooking the Narrows.
- **National Lighthouse Museum** (`200 The Promenade at Lighthouse Point`, St. George) — Red-brick US Lighthouse Service Depot buildings right beside the Ferry.
- **Staten Island Zoo** (`614 Broadway`, West Brighton) & **Clove Lakes Boathouse** (`1150 Clove Rd`).
- **Higher Education & Signature High Schools:** **Wagner College** (Grymes Hill hilltop Collegiate Gothic campus), **CUNY College of Staten Island** (Willowbrook neo-classical red-brick campus), **New Dorp HS**, **Port Richmond HS**, **Tottenville HS**, **Susan E. Wagner HS**, **Monsignor Farrell HS**, **St. Peter's Boys HS**, **P.S. 15** (LPC landmark, `98 Grant St`).
- **Staten Island Churches & Steeples:** Historic brick/stone Gothic & Colonial Revival church steeples (e.g., St. Peter's St. George, St. Andrew's Richmondtown, St. Mary's Rosebank) that punctuate neighborhood skylines and give wayfinding sightlines.

---

## 3. Tier 3 — Staten Island Vernacular Building Families GTA Cannot Substitute

Our `114,054`-building database shows **91.9% of Staten Island (`104,735` buildings)** falls into Northeastern residential/mixed-use typologies that look completely foreign when replaced with Los Santos stucco:

| Vernacular Family | Count in SI DB | Where It Dominates | Why GTA Fails & What Procedural Kit Is Needed |
| :--- | :---: | :--- | :--- |
| **1. NYC Attached Rowhouses & Semi-Detached Duplexes** | `67,232` (`58.9%`) | Mid-Island, East Shore, New Dorp, Great Kills, Eltingville, Westerleigh | GTA has almost no East Coast vinyl/brick attached duplexes with front entry stoops, aluminum awnings, narrow concrete driveways, and pitched asphalt-shingle gables. Build a **modular 6-variant semi-detached/townhouse kit** (brick lower + vinyl upper, front garage "high-ranch", bow-window brick rowhouse). |
| **2. North Shore Victorian / Queen Anne / Clapboard Detached Homes** | `31,493` (`27.6%`) | St. George, New Brighton, Tompkinsville, Stapleton, West Brighton, Port Richmond, Tottenville | Steep gabled roofs, timber clapboard/shingle siding, wraparound wooden front porches with columns/balustrades, bay windows, raised stone basements on sloped hills. GTA's flat-roof LA bungalows look completely wrong here. |
| **3. NYC 2–3 Story Mixed-Use Brick Storefronts ("Taxpayers" & Corner Bodegas)** | `3,712` (`3.3%`) | Bay St, Victory Blvd, Castleton Ave, Port Richmond Ave, Forest Ave, New Dorp Ln, Amboy Rd | Ground-floor glass storefront + roll-down metal security shutter + striped fabric awning + illuminated deli/pizzeria/barbershop blade sign, with 1–2 stories of red/tan brick apartments with fire escapes & double-hung windows above. **Single highest-impact neighborhood commercial kit.** |
| **4. Prewar & Mid-Century Brick Apartment Blocks (4–8 Stories)** | `2,837` (`2.5%`) | St. George, Silver Lake, Victory Blvd, Bay St, Shore Acres (`700 Victory Blvd`, `52 m` tall `35A Bay St`, etc.) | Red/buff brick courtyard apartments with limestone cornices, recessed lobbies, casement/double-hung grids, and exterior steel fire escapes. |
| **5. East Coast Strip Plazas, Diner Chrome Boxes & Auto Shops** | Included above | Hylan Blvd, Richmond Ave, Forest Ave, Arthur Kill Rd | Stainless-steel/neon NJ-NY roadside diners, brick auto-body garages, bagel/pizza strip centers with mansard shingled rooflines. |

---

## 4. Tier 4 — Irreplaceable NYC & Staten Island Streetscape Props (Highest Immersion-Per-Poly ROI)

Replacing Los Santos props with this **~28-prop NYC/Staten Island kit** transforms EVERY single street on the island immediately — even before custom hero buildings are finished:

### A. Traffic, Signals & Street Signage (Critical — Eliminates "Los Angeles" Feel)
1. **NYC Green Street-Name Blades (`D3-1`)** — White Clearview/Highway Gothic lettering on reflective NYC DOT green aluminum blades mounted on signal mast arms & poles *(initial prototypes in `atlas_environment`)*.
2. **NYC Cast-Iron/Aluminum Traffic Signal Poles (M-2 / S-1) & Yellow Signal Heads** — Black/dark-green fluted poles with horizontal mast arms, yellow 3-aspect signal housings, and **NYC countdown pedestrian heads (white hand / walking figure)**.
3. **NYC Parking Regulation Signs** — Iconic stacked red/white **No Standing / Alternate Side Street Cleaning (broom icon)** signs on U-channel steel posts.
4. **NYC "One Way" Black/White Arrows & School Zone / Bus Lane / Speed Camera Signs**.
5. **NYC Green Highway Guide Signs** — Staten Island Expressway (`I-278`), Korean War Veterans Pkwy, West Shore Expy (`NY 440`), Verrazzano Bridge approach gantries.

### B. Utilities, Lighting & Hydrants
6. **NYC Silver/Black Dresser Cast-Iron Fire Hydrant** — GTA's yellow California hydrants immediately scream Los Angeles; NYC hydrants are iconic silver-gray with black caps/nozzles (or FDNY color-coded bonnets).
7. **NYC DOT Cobra-Head Aluminum Streetlights & Historic "Bishop's Crook" / Tear-Drop Lamps** — Used along St. George, Bay St, and historic residential avenues.
8. **Timber ConEd Utility Poles with Crossarms, Cylindrical Pole-Mount Transformers & Overhead Service Drops** — Signature look across virtually every Staten Island residential street *(Wave 1 kit started in `atlas_environment`)*.
9. **FDNY Red Street Fire Alarm Callbox Pedestal** — Classic NYC cast-iron red pedestal box at street corners.
10. **ConEd / NYC DEP Cast-Iron Manhole Covers & Granite Curb Catch Basins** (steam/utility grates).

### C. Transit & Pedestrian Furniture
11. **MTA NYC Bus Stop Totem (`S40/S42/S44/S51/S52/S53/S74/S78/S79-SBS/SIM1C`) + Glass & Dark-Steel Bus Shelter** — With backlit ad panel and blue/white MTA route guidebox.
12. **NYC LinkNYC Wi-Fi Kiosk** — Sleek gray/black vertical dual-screen sidewalk kiosk along Bay St, Victory Blvd, Richmond Ave, Hylan Blvd.
13. **DSNY Green Wire-Mesh Corner Litter Baskets & "BigBelly" Solar Trash Compactors**.
14. **USPS Blue Collection Mailbox & Dark-Green Relay Storage Box**.
15. **NYC Parks Green Cast-Iron Bench ("1939 World's Fair Bench")** — Curved wood slats + black/green scrolled iron armrests for Clove Lakes, Silver Lake, FDR Boardwalk, and civic plazas.
16. **NYC Newsstands & Sidewalk Newspaper Honor Boxes**.
17. **Bodega / Storefront Kit:** Roll-down corrugated steel security gate (open + closed variants), striped fabric awning, neon "DELI / PIZZA / GROCERY / LOTTO" window signs, sidewalk produce stand, milk-crate stacks, exterior black steel fire escape ladder/balcony modules.

### D. Waterfront, Boardwalk & Staten Island Nature (NO Palm Trees!)
18. **FDR Boardwalk Timber Decking, Concrete Light Standards, Blue Wood Benches & Steel Pipe Railings** (South Beach / Midland Beach).
19. **Harbor Timber Pier Pilings, Concrete Sea Wall Riprap & Ferry Slip Fenders** (St. George / Stapleton / Rosebank / Tottenville).
20. **Northeastern Deciduous Street Trees & Foliage (Replacing ALL GTA Palm Trees!):** From NYC Street Tree Census (`105,318` Staten Island trees), the top 5 species to model/swap are: **Callery Pear, London Planetree, Pin Oak, Red Maple, and Norway Maple**, plus **Northeastern marsh Phragmites reeds** (West Shore / Freshkills / Great Kills) and **Eastern White Pine / Oak Greenbelt forest canopy**.
21. **Chain-Link Perimeter Fences, Galvanized Steel W-Beam Guardrails & Concrete Jersey Barriers** (NYC highway & NYCHA parcel boundaries).

---

## 5. Recommended Build Priority Order (Maximum Visual Return)

1. **Priority 1 (Island-Wide Instant Immersion):** Finish & roll out the **Tier 4 NYC Streetscape Prop Pack** (`atlas-environment`: NYC hydrants, MTA bus stops/shelters, NYC traffic signals & stacked parking signs, DSNY trash baskets, LinkNYC, Northeastern street trees replacing any GTA palms, bodega awnings/gates).
2. **Priority 2 (Skyline & Approaches):** **Verrazzano-Narrows Bridge**, **Bayonne Bridge**, **Empire Outlets + SIUH Ballpark**, **St. George Theatre**, and the **SIR elevated/cut station kit** (21 stations built from 3 modular station archetypes).
3. **Priority 3 (RP Hubs & Civic Anchor Points):** **NYPD 120th / 121st / 122nd / 123rd Precincts**, **FDNY red-brick station kit** (Rescue 5 + Engine 153 + Marine 9), **RUMC & SIUH North hospitals**.
4. **Priority 4 (Procedural Island Fill Using the Street Reference Atlas):** Feed `C:\Users\Shadow\atlas-gis-cache\street_reference_atlas\streets_ai_catalog.jsonl` + `procedural_street_grammar.json` + the `3,505` street reference cards into the Blender/Python generator using the **5 Tier 3 Vernacular Kits** (NYC semi-detached duplexes, North Shore Victorians, 2–3 story brick bodega storefronts, prewar brick apartments, Hylan/Richmond commercial plazas).
