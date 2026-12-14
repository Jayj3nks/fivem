-- Project Atlas: 1:1 Full-Island Staten Island GPS Minimap & Interactive Map (Zero Los Santos Ghosts!)
local fullOpen = false

CreateThread(function()
    while true do
        -- Suppress GTA V's clipped Los Santos retail radar so only our exact 1:1 Staten Island GPS renders!
        DisplayRadar(false)
        local ped = PlayerPedId()
        if ped ~= 0 then
            local coords = GetEntityCoords(ped)
            local hdg = GetEntityHeading(ped)
            local camRot = GetGameplayCamRot(2)
            local camH = (camRot.z + 360.0) % 360.0
            local spd = GetEntitySpeed(ped)
            local hp = math.max(0, GetEntityHealth(ped) - 100)
            local arm = GetPedArmour(ped)
            local stHash, crossHash = GetStreetNameAtCoord(coords.x, coords.y, coords.z)
            local stName = GetStreetNameFromHashKey(stHash)
            if not stName or stName == "" then stName = "STATEN ISLAND, NY" end
            if crossHash and crossHash ~= 0 then
                local cn = GetStreetNameFromHashKey(crossHash)
                if cn and cn ~= "" then stName = stName .. " / " .. cn end
            end
            SendNUIMessage({
                type = "update",
                x = coords.x,
                y = coords.y,
                h = hdg,
                camH = camH,
                speed = spd,
                hp = hp,
                arm = arm,
                street = string.upper(stName),
            })
        end
        Wait(50)
    end
end)

local function setFullMap(open)
    fullOpen = open
    SetNuiFocus(open, open)
    SendNUIMessage({ type = "toggleFull", open = open })
end

RegisterCommand("simap", function() setFullMap(not fullOpen) end, false)
RegisterCommand("maplayer", function() SendNUIMessage({ type = "toggleLayer" }) end, false)
RegisterKeyMapping("simap", "Toggle Full Staten Island 1:1 Map", "keyboard", "M")

RegisterNUICallback("closeMap", function(_, cb)
    setFullMap(false)
    cb("ok")
end)

RegisterNUICallback("teleportTo", function(data, cb)
    setFullMap(false)
    local tx, ty = tonumber(data.x), tonumber(data.y)
    if tx and ty then
        CreateThread(function()
            local ped = PlayerPedId()
            local veh = GetVehiclePedIsIn(ped, false)
            local ent = (veh ~= 0 and GetPedInVehicleSeat(veh, -1) == ped) and veh or ped
            FreezeEntityPosition(ent, true)
            SetEntityCoordsNoOffset(ent, tx, ty, 65.0, false, false, false)
            RequestCollisionAtCoord(tx, ty, 65.0)
            local t = 0
            while not HasCollisionLoadedAroundEntity(ent) and t < 50 do Wait(50); t = t + 1 end
            local found, gz = GetGroundZFor_3dCoord(tx, ty, 180.0, false)
            if found and gz > -10.0 then
                SetEntityCoordsNoOffset(ent, tx, ty, gz + 1.2, false, false, false)
            end
            FreezeEntityPosition(ent, false)
        end)
    end
    cb("ok")
end)
