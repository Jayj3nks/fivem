-- SPDX-License-Identifier: GPL-3.0-or-later
fx_version 'cerulean'
game 'gta5'
lua54 'yes'
description 'Experimental read-only rotating city activity board'
version '0.1.0'
dependency 'ox_lib'
shared_script '@ox_lib/init.lua'
server_scripts {'catalog.lua', 'server.lua'}
client_script 'client.lua'
