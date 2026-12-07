fx_version 'cerulean'
game 'gta5'

name 'srp_telemetry'
description 'Lightweight server-only economy faucet/sink and player session retention logger.'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

server_only 'yes'

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    'server/main.lua',
}

dependencies {
    'oxmysql',
    'srp_config',
}
