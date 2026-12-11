-- SPDX-License-Identifier: GPL-3.0-or-later
-- Event- and command-driven client bridge for srp_arenas (0.00 ms idle — zero tick loops).
-- Strictly clears temporary arena weapons & restores coordinates upon exit.

local inArena = false

local function teleportPedSafe(coords)
    if not coords then return end
    local ped = cache and cache.ped or PlayerPedId()
    if ped and ped ~= 0 then
        SetEntityCoordsNoOffset(ped, coords.x + 0.0, coords.y + 0.0, coords.z + 0.0, false, false, false)
    end
end

RegisterNetEvent('srp_arenas:client:enterIsolated', function(info)
    if type(info) ~= 'table' then return end
    inArena = true
    teleportPedSafe(info.spawn)
    lib.notify({
        title = 'Arena Lobby #' .. tostring(info.lobbyId),
        description = ('Isolated bucket %d (%s / %s). Type /%s to exit safely.'):format(info.bucket or 0, tostring(info.mode), tostring(info.role), SRPArenasConfig.command),
        type = 'inform',
        duration = 8000,
    })
end)

RegisterNetEvent('srp_arenas:client:exitRestore', function(info)
    inArena = false
    if type(info) == 'table' and info.coords then
        teleportPedSafe(info.coords)
    end
    local ped = cache and cache.ped or PlayerPedId()
    if ped and ped ~= 0 and type(SetCurrentPedWeapon) == 'function' then
        SetCurrentPedWeapon(ped, joaat('WEAPON_UNARMED'), true)
    end
    if type(info) == 'table' and info.reason then
        lib.notify({ title = 'Arena Exit', description = info.reason, type = 'inform' })
    end
end)

local function openArenaMenu()
    if inArena then
        local r = lib.callback.await('srp_arenas:leaveLobby', false)
        lib.notify({ title = 'Arena', description = (r and r.message) or 'Exited.', type = 'inform' })
        return
    end
    local data = lib.callback.await('srp_arenas:getLobbies', false)
    if not data or not data.enabled then
        lib.notify({
            title = 'Competitive Arenas',
            description = (data and data.message) or 'Disabled pending 2-player isolation testing.',
            type = 'inform',
        })
        return
    end
    local options = {
        {
            title = 'Create Isolated Arena Lobby',
            description = 'Runs in a dedicated OneSync routing bucket; RP money & inventory untouched.',
            icon = 'shield',
            onSelect = function()
                local mOpts = {}
                for k, v in pairs(SRPArenasConfig.modes) do
                    mOpts[#mOpts + 1] = { value = k, label = v.label }
                end
                local inp = lib.inputDialog('Create Arena Lobby', {
                    { type = 'select', label = 'Mode', options = mOpts, default = 'dm', required = true },
                    { type = 'input', label = 'Lobby Title', min = 3, max = 48, required = true },
                    { type = 'number', label = 'Max Players', default = 8, min = 2, max = 12, required = true },
                    { type = 'input', label = 'Private Join Code (optional, 4+ chars)', max = 12, required = false },
                })
                if not inp then return end
                local r = lib.callback.await('srp_arenas:createLobby', false, inp[1], inp[2], inp[3], inp[4])
                lib.notify({ title = 'Arena', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        },
    }
    for i = 1, #(data.lobbies or {}) do
        local l = data.lobbies[i]
        options[#options + 1] = {
            title = ('#%d [%s] %s (%d/%d)%s'):format(l.id, tostring(l.mode):upper(), l.title, l.players, l.maxPlayers, l.isPrivate and ' [PRIVATE]' or ''),
            icon = 'crosshairs',
            onSelect = function()
                local code = nil
                if l.isPrivate then
                    local inp = lib.inputDialog('Private Lobby Code', { { type = 'input', label = 'Code', required = true } })
                    if not inp then return end
                    code = inp[1]
                end
                local r = lib.callback.await('srp_arenas:joinLobby', false, l.id, code, false)
                lib.notify({ title = 'Arena', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_arenas_main', title = 'Isolated Competitive Arenas', options = options })
    lib.showContext('srp_arenas_main')
end

RegisterCommand(SRPArenasConfig.command, openArenaMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPArenasConfig.command, 'Browse or exit optional isolated competitive arena lobbies (when enabled)')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    inArena = false
    if lib.getOpenContextMenu and lib.getOpenContextMenu() == 'srp_arenas_main' then
        lib.hideContext(false)
    end
end)
