fx_version 'cerulean'
game 'gta5'

name 'srp_dispatch_lite'
description 'Lightweight P0 interim staffed 911/311 emergency call & blip alert system. Auto-disables when KNB_CAD (P1) is enabled.'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

client_scripts {
    'client/main.lua',
}

server_scripts {
    'server/main.lua',
}

dependencies {
    'ox_lib',
    'qbx_core',
    'srp_config',
    'srp_security',
}
