return {
    shellUndergroundOffset = 50.0,

    apartmentOptions = {
        {
            interior = 'DellPerroHeightsApt4',
            label = 'Del Perro Heights Apt',
            description = 'Enjoy ocean views far away from tourists and bums on Del Perro Beach.',
            enter = vec3(-1447.35, -537.84, 34.74)
        },
        {
            interior = 'DellPerroHeightsApt7',
            label = 'Del Perro Heights Apt',
            description = 'Luxury Del Perro Heights apartment complex! For all you voyeurs out there!',
            enter = vec3(-1447.35, -537.84, 34.74)
        },
        {
            interior = '4IntegrityWayApt28',
            label = '4 Integrity Way Apt',
            description = 'This is such an promosing neighborhood, you can literally see the construction from your window!',
            enter = vec3(-59.4, -616.29, 37.36)
        },
        {
            interior = '4IntegrityWayApt30',
            label = '4 Integrity Way Apt',
            description = 'An apartment so expansive, all your friends will immediately know how much you paid for it.',
            enter = vec3(-47.52, -585.86, 37.95)
        },
        {
            interior = 'RichardMajesticApt2',
            label = 'Richard Majestic Apt',
            description = 'This breathtaking luxury condo is a stone\'s throw from AKAN Records and a Sperm Donor Clinic.',
            enter = vec3(-936.15, -378.91, 38.96)
        },
        {
            interior = 'TinselTowersApt42',
            label = 'Tinsel Towers Apt',
            description = 'A picture-perfect lateral living experience in one of Los Santos most sought-after tower blocks.',
            enter = vec3(-614.58, 46.52, 43.59)
        },
    },

    interiors = {
        [`furnitured_midapart`] = {
			firstspawn = vec3(1.46, -10.33, 0.0),
            exit = vec3(1.46, -10.33, 0.0),
            clothing = vec3(6.03, 9.3, 0.0),
            stash = vec3(6.91, 3.94, 0.0),
            logout = vec3(4.07, 7.89, 0.0)
        },
        ['4IntegrityWayApt28'] = {
			firstspawn = vec4(-26.66, -596.81, 79.03, 67.54), -- Defines the location of the first player ped spawn inside an apartment (character clothing/body customisation)
            exit = vec4(-30.58, -595.4, 80.03, 246.95), -- Defines player apartment exit/apartment menu location
            clothing = vec3(-38.25, -589.71, 78.83), -- Defines apartment clothing menu location
            stash = vec3(-12.1, -598.26, 79.43), -- Defines apartment stash menu location
            logout = vec3(-37.14, -583.65, 78.83) -- Defines apartment logout menu location
        },
        ['4IntegrityWayApt30'] = {
			firstspawn = vec4(-15.94, -583.62, 89.11, 157.65),
            exit = vec4(-17.41, -588.17, 90.11, 338.23),
            clothing = vec3(-38.11, -583.48, 83.92),
            stash = vec3(-26.95, -588.61, 90.12),
            logout = vec3(-37.28, -577.89, 83.91)
        },
        ['DellPerroHeightsApt4'] = {
			firstspawn = vec4(-1454.73, -537.03, 73.04, 212.89),
            exit = vec4(-1453.02, -539.5, 74.04, 35.33),
            clothing = vec3(-1449.88, -549.25, 72.84),
            stash = vec3(-1466.83, -527.03, 73.44),
            logout = vec3(-1454.08, -553.25, 72.84)
        },
        ['DellPerroHeightsApt7'] = {
			firstspawn = vec4(-1457.03, -524.08, 55.93, 123.32),
            exit = vec3(-1458.5, -520.89, 56.93),
            clothing = vec3(-1467.46, -537.28, 50.73),
            stash = vec3(-1457.44, -531.26, 56.94),
            logout = vec3(-1471.83, -533.47, 50.72)
        },
        ['RichardMajesticApt2'] = {
			firstspawn = vec4(-916.66, -367.19, 113.27, 294.44),
            exit = vec4(-913.99, -365.81, 114.27, 115.17),
            clothing = vec3(-903.79, -363.99, 113.07),
            stash = vec3(-928.04, -377.22, 113.67),
            logout = vec3(-900.27, -368.65, 113.07)
        },
        ['TinselTowersApt42'] = {
			firstspawn = vec4(-607.7, 58.84, 97.2, 264.63),
            exit = vec4(-604.06, 58.99, 98.2, 91.45),
            clothing = vec3(-594.63, 56.15, 97.0),
            stash = vec3(-622.36, 55.09, 97.6),
            logout = vec3(-593.71, 50.18, 97.0)
        },
        ['GTAOHouseMid1'] = {
			firstspawn = vec4(346.71, -1008.01, -100.2, 177.48),
            exit = vec4(346.76, -1011.52, -99.2, 358.57),
            clothing = vec3(350.84, -993.9, -99.2),
            stash = vec3(351.98, -998.8, -99.2),
            logout = vec3(349.24, -995.09, -99.2)
        },
        ['GTAOHouseLow1'] = {
			firstspawn = vec4(259.66, -1003.63, -100.01, 296.47),
            exit = vec4(266.2, -1007.03, -100.92, 6.02),
            clothing = vec3(260.4, -1003.27, -99.01),
            stash = vec3(265.96, -999.37, -99.01),
            logout = vec3(262.91, -1002.92, -99.01)
        },
    },

    -- Starter catalog seeded non-destructively (one-time purchase, no recurring upkeep/rent).
    defaultListings = {
        {
            name = 'Forum Drive Starter Bungalow',
            interior = 'GTAOHouseLow1',
            price = 18000,
            coords = vec3(-14.87, -1441.18, 31.19),
            garage = vec4(-22.4, -1434.2, 30.65, 180.0),
        },
        {
            name = 'Grove Street Cottage',
            interior = 'GTAOHouseLow1',
            price = 20000,
            coords = vec3(114.4, -1961.1, 21.33),
            garage = vec4(104.7, -1956.8, 20.75, 45.0),
        },
        {
            name = 'Sandy Shores Desert Home',
            interior = 'GTAOHouseLow1',
            price = 22000,
            coords = vec3(1879.9, 3922.2, 33.21),
            garage = vec4(1874.2, 3915.4, 33.0, 208.0),
        },
        {
            name = 'Paleto Bay Procopio House',
            interior = 'GTAOHouseMid1',
            price = 38000,
            coords = vec3(-367.5, 6341.4, 29.85),
            garage = vec4(-376.1, 6343.6, 29.84, 38.0),
        },
        {
            name = 'Mirror Park Townhouse',
            interior = 'GTAOHouseMid1',
            price = 48000,
            coords = vec3(979.6, -716.2, 58.22),
            garage = vec4(970.4, -712.7, 57.62, 130.0),
        },
        {
            name = 'Vespucci Canals Flat',
            interior = 'GTAOHouseMid1',
            price = 55000,
            coords = vec3(-1103.5, -1059.3, 2.15),
            garage = vec4(-1108.9, -1051.2, 2.15, 210.0),
        },
        {
            name = 'Del Perro Heights Suite 4',
            interior = 'DellPerroHeightsApt4',
            price = 75000,
            coords = vec3(-1442.2, -545.1, 34.74),
            garage = vec4(-1462.6, -523.7, 34.2, 35.0),
        },
        {
            name = 'Richards Majestic Suite 2',
            interior = 'RichardMajesticApt2',
            price = 95000,
            coords = vec3(-931.6, -384.2, 38.96),
            garage = vec4(-941.4, -396.3, 38.4, 205.0),
        },
        {
            name = 'Tinsel Towers Penthouse 42',
            interior = 'TinselTowersApt42',
            price = 120000,
            coords = vec3(-619.4, 41.2, 43.59),
            garage = vec4(-610.2, 31.4, 43.1, 180.0),
        },
        {
            name = '4 Integrity Way Duplex 30',
            interior = '4IntegrityWayApt30',
            price = 140000,
            coords = vec3(-41.9, -581.5, 37.95),
            garage = vec4(-34.1, -607.2, 35.1, 160.0),
        },
    }
}
