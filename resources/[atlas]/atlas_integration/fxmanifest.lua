fx_version 'cerulean'
game 'gta5'
lua54 'yes'

name 'atlas_integration'
author 'Project Atlas — Worktree 09 (atlas-integration)'
description 'Staging-only map QA, locked 7-stop benchmark route, MLO transition tester, and telemetry collector. Never enable in production.'
version '1.0.0'

shared_scripts {
    'config.lua',
}

client_scripts {
    'client/benchmark_harness.lua',
}

server_scripts {
    'server/staging_harness.lua',
}
