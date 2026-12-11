local isVisible = false
local openingBank = false
local progressBar = Config.progressbar == 'circle' and lib.progressCircle or lib.progressBar
PlayerPed = cache.ped

lib.onCache('ped', function(newPed)
	PlayerPed = newPed
end)

local function nuiHandler(val)
    isVisible = val
    SetNuiFocus(val, val)
end

local function openBankUI(isAtm)
    SendNUIMessage({action = 'setLoading', status = true})
    nuiHandler(true)
    lib.callback('renewed-banking:server:initalizeBanking', false, function(accounts)
        if not accounts then
            nuiHandler(false)
            lib.notify({title = locale('bank_name'), description = locale('loading_failed'), type = 'error'})
            return
        end
        SetTimeout(1000, function()
            SendNUIMessage({
                action = 'setVisible',
                status = isVisible,
                accounts = accounts,
                loading = false,
                atm = isAtm
            })
        end)
    end)
end

RegisterNetEvent('Renewed-Banking:client:openBankUI', function(data)
    if isVisible or openingBank then return end
    openingBank = true
    local txt = data.atm and locale('open_atm') or locale('open_bank')
    TaskStartScenarioInPlace(PlayerPed, 'PROP_HUMAN_ATM', 0, true)
    if progressBar({
        label = txt,
        duration = math.random(3000,5000),
        position = 'bottom',
        useWhileDead = false,
        allowCuffed = false,
        allowFalling = false,
        canCancel = true,
        disable = {
            car = true,
            move = true,
            combat = true,
            mouse = false,
        }
    }) then
        openingBank = false
        openBankUI(data.atm)
        Wait(500)
        ClearPedTasksImmediately(PlayerPed)
    else
        openingBank = false
        ClearPedTasksImmediately(PlayerPed)
        lib.notify({title = locale('bank_name'), description = locale('canceled'), type = 'error'})
    end
end)

RegisterNUICallback('closeInterface', function(_, cb)
    nuiHandler(false)
    cb('ok')
end)

RegisterCommand('closeBankUI', function() nuiHandler(false) end, false)

local bankActions = {'deposit', 'withdraw', 'transfer'}
CreateThread(function ()
    for k=1, #bankActions do
        RegisterNUICallback(bankActions[k], function(data, cb)
            local newTransaction = lib.callback.await('Renewed-Banking:server:'..bankActions[k], false, data)
            cb(newTransaction)
        end)
    end
    exports.ox_target:addModel(Config.atms, {{
        name = 'renewed_banking_openui',
        event = 'Renewed-Banking:client:openBankUI',
        icon = 'fas fa-money-check',
        label = locale('view_bank'),
        atm = true,
        canInteract = function(_, distance)
            return distance < 2.5
        end
    }})
end)

local pedSpawned = false
local blips = {}
local targetZones = {}
local activeBankPrompt = nil

local function hideBankPrompt(id)
    if id == nil or activeBankPrompt == id then
        if activeBankPrompt ~= nil then
            lib.hideTextUI()
            activeBankPrompt = nil
        end
    end
end

local function counterCoordsInFront(coords, offset)
    local rad = math.rad(coords.w)
    return vec3(
        coords.x - math.sin(rad) * offset,
        coords.y + math.cos(rad) * offset,
        coords.z
    )
end

function CreatePeds()
    if pedSpawned then return end
    for k = 1, #Config.peds do
        local pedCfg = Config.peds[k]
        local coords = pedCfg.coords
        local canManage = pedCfg.createAccounts == true
        local frontCoords = counterCoordsInFront(coords, 1.5)
        local targetOptions = {{
            name = 'renewed_banking_accountmng_' .. k,
            event = 'Renewed-Banking:client:accountManagmentMenu',
            icon = 'fas fa-money-check',
            label = locale('manage_bank'),
            atm = false,
            distance = 3.5,
            canInteract = function(_, distance)
                return distance < 3.5 and canManage and not isVisible and not openingBank
            end
        },{
            name = 'renewed_banking_openui_' .. k,
            event = 'Renewed-Banking:client:openBankUI',
            icon = 'fas fa-money-check',
            label = locale('view_bank'),
            atm = false,
            distance = 3.5,
            canInteract = function(_, distance)
                return distance < 3.5 and not isVisible and not openingBank
            end
        }}

        -- Customer-side target sphere prevents Fleeca/Pacific counter glass from blocking ox_target raycasts.
        targetZones[k] = exports.ox_target:addSphereZone({
            coords = frontCoords,
            radius = 2.0,
            debug = false,
            options = targetOptions
        })

        local pedPoint = lib.points.new({
            coords = coords,
            distance = 80,
            model = joaat(pedCfg.model),
            heading = coords.w,
            ped = nil,
            targetOptions = targetOptions
        })

        function pedPoint:onEnter()
            if not lib.requestModel(self.model, 10000) then return end

            self.ped = CreatePed(0, self.model, self.coords.x, self.coords.y, self.coords.z-1, self.heading, false, false)
            SetEntityHeading(self.ped, self.heading)
            SetModelAsNoLongerNeeded(self.model)

            TaskStartScenarioInPlace(self.ped, 'PROP_HUMAN_STAND_IMPATIENT', 0, true)
            FreezeEntityPosition(self.ped, true)
            SetEntityInvincible(self.ped, true)
            SetBlockingOfNonTemporaryEvents(self.ped, true)
            exports.ox_target:addLocalEntity(self.ped, self.targetOptions)
        end

        function pedPoint:onExit()
            if self.ped and DoesEntityExist(self.ped) then
                exports.ox_target:removeLocalEntity(self.ped, {
                    'renewed_banking_accountmng_' .. k,
                    'renewed_banking_openui_' .. k
                })
                DeletePed(self.ped)
            end
            self.ped = nil
        end

        -- Proximity [E] fallback prompt at the front of the teller counter (0.00 ms idle away from banks).
        local promptText = canManage
            and ('[E] - %s  |  [G] - %s'):format(locale('view_bank'), locale('manage_bank'))
            or ('[E] - %s'):format(locale('view_bank'))
        local counterPoint = lib.points.new({
            coords = frontCoords,
            distance = 3.0,
        })

        function counterPoint:nearby()
            local unavailable = isVisible or openingBank or IsPedInAnyVehicle(PlayerPed, false) or LocalPlayer.state.isDead
            if unavailable then
                hideBankPrompt(k)
                return
            end
            if activeBankPrompt ~= k then
                activeBankPrompt = k
                lib.showTextUI(promptText, { icon = 'building-columns' })
            end
            if IsControlJustReleased(0, 38) then
                hideBankPrompt(k)
                TriggerEvent('Renewed-Banking:client:openBankUI', { atm = false })
            elseif canManage and IsControlJustReleased(0, 47) then
                hideBankPrompt(k)
                TriggerEvent('Renewed-Banking:client:accountManagmentMenu')
            end
        end

        function counterPoint:onExit()
            hideBankPrompt(k)
        end

        blips[k] = AddBlipForCoord(coords.x, coords.y, coords.z-1)
        SetBlipSprite(blips[k], 108)
        SetBlipDisplay(blips[k], 4)
        SetBlipScale  (blips[k], 0.80)
        SetBlipColour (blips[k], 2)
        SetBlipAsShortRange(blips[k], true)
        BeginTextCommandSetBlipName('STRING')
        AddTextComponentString('Bank')
        EndTextCommandSetBlipName(blips[k])
    end
    pedSpawned = true
end

function DeletePeds()
    if not pedSpawned then return end
    hideBankPrompt(nil)
    for k, zoneId in pairs(targetZones) do
        exports.ox_target:removeZone(zoneId)
        targetZones[k] = nil
    end
    local points = lib.points.getAllPoints()
    for i = 1, #points do
        if points[i].ped and DoesEntityExist(points[i].ped) then
            DeletePed(points[i].ped)
        end
        points[i]:remove()
    end
    for i = 1, #blips do
        if DoesBlipExist(blips[i]) then
            RemoveBlip(blips[i])
        end
    end
    blips = {}
    pedSpawned = false
end

AddEventHandler('onResourceStop', function(resource)
    if resource ~= GetCurrentResourceName() then return end
    exports.ox_target:removeModel(Config.atms, {'renewed_banking_openui'})
    DeletePeds()
end)

RegisterNetEvent('Renewed-Banking:client:sendNotification', function(msg)
    if not msg then return end
    SendNUIMessage({
        action = 'notify',
        status = msg,
    })
end)

RegisterNetEvent('Renewed-Banking:client:viewAccountsMenu', function()
    TriggerServerEvent('Renewed-Banking:server:getPlayerAccounts')
end)
