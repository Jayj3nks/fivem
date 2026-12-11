fx_version 'cerulean'
game 'gta5'

name 'srp_crew'
author 'ShadowRP'
description 'Server-validated recruitable NPC street crew squad (follow, guard corner, ride in vehicle, defensive stance)'
version '1.0.0'

lua54 'yes'
use_experimental_fxv2_oal 'yes'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

client_scripts {
    '@qbx_core/modules/playerdata.lua',
    'client/main.lua',
}

server_scripts {
    'server/main.lua',
}

dependencies {
    'ox_lib',
    'qbx_core',
}
