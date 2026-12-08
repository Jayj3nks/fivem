-- Event/zone-driven client for srp_rentals (0.00 ms idle — zero tick loops).

local createdBlips = {}
local createdZones = {}

local function openKioskMenu(kiosk)
    local state = lib.callback.await('srp_rentals:getState', false)
    if not state then return end
    local options = {}

    if state.hasRental and state.rental then
        options[#options + 1] = {
            title = ('Return %s (%s) — +$%d refund'):format(state.rental.label, state.rental.plate, state.rental.refund),
            description = 'Park near this kiosk and return your rental for 40% deposit back.',
            icon = 'rotate-left',
            iconColor = '#40c057',
            onSelect = function()
                local res = lib.callback.await('srp_rentals:returnVehicle', false)
                lib.notify({ title = 'Vehicle Rentals', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        }
    end

    local cat = state.catalog or {}
    for i = 1, #cat do
        local v = cat[i]
        options[#options + 1] = {
            title = ('Rent %s — $%d'):format(v.label, v.price),
            description = ('%s (Returns $%d deposit)'):format(v.desc, v.refund),
            icon = v.icon or 'car',
            onSelect = function()
                local res = lib.callback.await('srp_rentals:rent', false, kiosk and kiosk.id or nil, v.model)
                lib.notify({ title = 'Vehicle Rentals', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error', duration = 6500 })
            end,
        }
    end

    lib.registerContext({
        id = 'srp_rentals_kiosk',
        title = kiosk and kiosk.label or 'Starter Vehicle Rentals',
        options = options,
    })
    lib.showContext('srp_rentals_kiosk')
end

local function openDirectory()
    local state = lib.callback.await('srp_rentals:getState', false)
    local options = {}
    if state and state.hasRental and state.rental then
        options[#options + 1] = {
            title = ('Active Rental: %s (%s)'):format(state.rental.label, state.rental.plate),
            description = 'Click while near any rental kiosk to return for 40% deposit refund.',
            icon = 'rotate-left',
            iconColor = '#40c057',
            onSelect = function()
                local res = lib.callback.await('srp_rentals:returnVehicle', false)
                lib.notify({ title = 'Vehicle Rentals', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        }
    end
    for i = 1, #SRPRentalsConfig.kiosks do
        local k = SRPRentalsConfig.kiosks[i]
        options[#options + 1] = {
            title = k.label,
            description = 'BMX ($100), Faggio ($250), Blista ($600), Sultan ($1100) — Click for GPS',
            icon = 'location-dot',
            onSelect = function()
                SetNewWaypoint(k.coords.x + 0.0, k.coords.y + 0.0)
                lib.notify({ title = 'GPS Set', description = k.label, type = 'inform' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_rentals_dir', title = 'Starter Vehicle Rental Kiosks', options = options })
    lib.showContext('srp_rentals_dir')
end

CreateThread(function()
    for i = 1, #SRPRentalsConfig.kiosks do
        local k = SRPRentalsConfig.kiosks[i]
        local b = AddBlipForCoord(k.coords.x, k.coords.y, k.coords.z)
        SetBlipSprite(b, 225)
        SetBlipColour(b, 5)
        SetBlipScale(b, 0.72)
        SetBlipAsShortRange(b, true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentSubstringPlayerName(k.label)
        EndTextCommandSetBlipName(b)
        createdBlips[#createdBlips + 1] = b

        local zid = exports.ox_target:addSphereZone({
            coords = k.coords,
            radius = 2.6,
            options = {
                {
                    name = 'srp_rental_' .. k.id,
                    icon = 'fa-solid fa-car-side',
                    label = 'Open ' .. k.label,
                    onSelect = function() openKioskMenu(k) end,
                },
            },
        })
        if zid then createdZones[#createdZones + 1] = zid end
    end
end)

RegisterCommand(SRPRentalsConfig.command, openDirectory, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPRentalsConfig.command, 'GPS guide for starter bicycle, moped & car rental kiosks (or return rental)')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for i = 1, #createdZones do
        pcall(function() exports.ox_target:removeZone(createdZones[i]) end)
    end
    for i = 1, #createdBlips do
        if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end
    end
end)
