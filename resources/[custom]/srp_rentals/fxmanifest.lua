fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'srp_rentals'
description 'Server-authoritative starter bicycle, moped, and car rentals with qbx.spawnVehicle & deposit refunds.'
version '1.0.0'
license 'GPL-3.0-or-later'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

server_scripts {
    '@qbx_core/modules/lib.lua',
    'server/main.lua',
}

client_scripts {
    'client/main.lua',
}

dependencies {
    'ox_lib',
    'ox_target',
    'qbx_core',
    'qbx_vehiclekeys',
    'srp_config',
    'srp_security',
}
