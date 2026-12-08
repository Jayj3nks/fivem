fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'srp_doj'
description 'Department of Justice court docket, legal filings, verdicts, and audited record expungements.'
version '1.0.0'
license 'GPL-3.0-or-later'

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    'server/main.lua',
}

client_scripts {
    'client/main.lua',
}

dependencies {
    'oxmysql',
    'ox_lib',
    'ox_target',
    'qbx_core',
    'srp_security',
}
