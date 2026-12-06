fx_version 'cerulean'
game 'gta5'

name 'srp_config'
description 'Centralized, profile-driven economy, balance, and feature-flag configuration for Qbox.'
author 'Jeremi / ChatGPT / Google Antigravity'
version '0.1.0'
license 'GPL-3.0-or-later'

lua54 'yes'

shared_scripts {
    '@ox_lib/init.lua',
    'config/profiles.lua',
    'shared/main.lua',
}

server_scripts {
    'server/main.lua',
}

dependencies {
    'ox_lib',
}
