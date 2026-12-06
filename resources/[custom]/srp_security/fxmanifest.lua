fx_version 'cerulean'
game 'gta5'

name 'srp_security'
description 'Server-authoritative rate limiting, input validation, distance checks, and MariaDB audit logging.'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

server_only 'yes'

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    '@ox_lib/init.lua',
    'config.lua',
    'server/audit.lua',
    'server/ratelimit.lua',
    'server/validators.lua',
    'server/main.lua',
}

dependencies {
    'oxmysql',
    'ox_lib',
    'srp_config',
}
