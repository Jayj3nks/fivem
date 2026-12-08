fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'srp_sports'
description 'Offline HTML5 Canvas leisure sports suite: Bowling, 8-Ball Pool, Golf, Basketball, and Tennis with MariaDB leaderboards.'
version '1.0.0'
license 'GPL-3.0-or-later'

ui_page 'html/index.html'

files {
    'html/index.html',
}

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
