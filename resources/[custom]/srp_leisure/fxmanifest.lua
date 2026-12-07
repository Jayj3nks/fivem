fx_version 'cerulean'
game 'gta5'

name 'srp_leisure'
description 'Local zero-DRM NUI Arcade Cabinets (Snake, Reflex, Memory) with DB high scores + Community Events / Car Meets (/events).'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

ui_page 'html/index.html'

files {
    'html/index.html',
}

shared_scripts {
    '@ox_lib/init.lua',
    'config.lua',
}

client_scripts {
    'client/main.lua',
}

server_scripts {
    '@oxmysql/lib/MySQL.lua',
    'server/main.lua',
}

dependencies {
    'ox_lib',
    'oxmysql',
    'ox_target',
    'qbx_core',
    'srp_security',
}
