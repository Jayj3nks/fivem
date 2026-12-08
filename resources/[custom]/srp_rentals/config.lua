-- Shared config for srp_rentals (starter vehicles verified against qbx_core/shared/vehicles.lua).
SRPRentalsConfig = {
    command = 'rentals',
    refundRatio = 0.40, -- 40% deposit returned when brought back to any rental kiosk
    kioskInteractRadius = 14.0,
    returnVehicleMaxDist = 28.0,

    vehicles = {
        { model = 'bmx',    label = 'BMX Bicycle',   price = 100,  vehType = 'bike',       icon = 'bicycle',    desc = 'Cheap pedal bike — never needs fuel.' },
        { model = 'faggio', label = 'Faggio Moped',  price = 250,  vehType = 'bike',       icon = 'motorcycle', desc = 'Nimble city scooter for starter errands.' },
        { model = 'blista', label = 'Dinka Blista',  price = 600,  vehType = 'automobile', icon = 'car-side',   desc = 'Compact hatchback with trunk storage.' },
        { model = 'sultan', label = 'Karin Sultan',  price = 1100, vehType = 'automobile', icon = 'car',        desc = '4-door AWD sedan for crew rides.' },
    },

    kiosks = {
        { id = 'legion',  label = 'Legion Square Rentals',   coords = vec3(215.2, -809.8, 30.7),   spawn = vec4(219.8, -804.6, 30.7, 249.0) },
        { id = 'lsia',    label = 'LSIA Airport Rentals',    coords = vec3(-1034.4, -2729.8, 20.1), spawn = vec4(-1026.2, -2734.5, 20.1, 240.0) },
        { id = 'pillbox', label = 'Pillbox Medical Rentals', coords = vec3(294.6, -607.2, 43.3),   spawn = vec4(290.8, -612.4, 43.4, 159.0) },
        { id = 'pier',    label = 'Del Perro Pier Rentals',  coords = vec3(-1601.5, -1049.2, 13.0), spawn = vec4(-1606.8, -1043.6, 13.0, 230.0) },
        { id = 'paleto',  label = 'Paleto Bay Rentals',      coords = vec3(-118.4, 6454.8, 31.4),  spawn = vec4(-124.2, 6449.5, 31.5, 224.0) },
    },
}
