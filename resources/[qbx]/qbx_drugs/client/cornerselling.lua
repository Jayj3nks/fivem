local config = require 'config.client'
local cornerselling = false
local hasTarget = false
local lastPed = {}
local stealingPed = nil
local stealData = {}
local currentOfferDrug = nil
local CurrentCops = 0
local textDrawn = false
local zoneMade = false
local lastBuyerPed = nil
local undercoverPed = nil

local function tooFarAway()
    exports.qbx_core:Notify(locale('error.too_far_away'), 'error')
    cornerselling = false
    LocalPlayer.state:set('srpCornerSelling', false, false)
    hasTarget = false
    currentOfferDrug = nil
end

local function robberyPed()
    if config.useTarget then
        local targetStealingPed = NetworkGetNetworkIdFromEntity(stealingPed)
        local options = {
            {
                name = 'stealingped',
                icon = 'fas fa-magnifying-glass',
                label = locale('info.search_ped'),
                onSelect = function()
                    lib.playAnim(cache.ped, 'pickup_object', 'pickup_low', 8.0, -8.0, -1, 1, 0, false, false, false)
                    Wait(2000)
                    ClearPedTasks(cache.ped)
                    TriggerServerEvent('qb-drugs:server:giveStealItems')
                    TriggerEvent('inventory:client:ItemBox', exports.ox_inventory:Items()[stealData.item], 'add')
                    stealingPed = nil
                    stealData = {}
                    exports.ox_target:removeEntity(targetStealingPed, 'stealingped')
                end,
                canInteract = function()
                    if IsEntityDead(stealingPed) then
                        return true
                    end
                end
            }
        }
        exports.ox_target:addEntity(targetStealingPed, options)
        CreateThread(function()
            while stealingPed do
                local pos = GetEntityCoords(cache.ped)
                local pedpos = GetEntityCoords(stealingPed)
                local dist = #(pos - pedpos)
                if dist > 100 then
                    stealingPed = nil
                    stealData = {}
                    exports.ox_target:removeEntity(targetStealingPed, 'stealingped')
                    break
                end
                Wait(0)
            end
        end)
    else
        CreateThread(function()
            while stealingPed do
                if IsEntityDead(stealingPed) then
                    local pos = GetEntityCoords(cache.ped)
                    local pedpos = GetEntityCoords(stealingPed)
                    if not config.useTarget and #(pos - pedpos) < 1.5 then
                        if not textDrawn then
                            textDrawn = true
                            lib.showTextUI(locale('info.pick_up_button'))
                        end
                        if IsControlJustReleased(0, 38) then
                            lib.hideTextUI()
                            textDrawn = false
                            lib.playAnim(cache.ped, 'pickup_object', 'pickup_low', 8.0, -8.0, -1, 1, 0, false, false, false)
                            Wait(2000)
                            ClearPedTasks(cache.ped)
                            TriggerServerEvent('qb-drugs:server:giveStealItems')
                            TriggerEvent('inventory:client:ItemBox', exports.ox_inventory:Items()[stealData.item], 'add')
                            stealingPed = nil
                            stealData = {}
                        end
                    end
                else
                    local pos = GetEntityCoords(cache.ped)
                    local pedpos = GetEntityCoords(stealingPed)
                    if #(pos - pedpos) > 100 then
                        stealingPed = nil
                        stealData = {}
                        break
                    end
                end
                Wait(0)
            end
        end)
    end
end

local function sellToPed(ped)
    hasTarget = true
    local targetPedSale = NetworkGetNetworkIdFromEntity(ped)
    local optionNamesTargetPed = {'selldrugs', 'declineoffer'}

    for i = 1, #lastPed, 1 do
        if lastPed[i] == ped then
            hasTarget = false
            return
        end
    end

    local successChance = math.random(1, 100)
    local getRobbed = math.random(1, 100)
    if successChance <= config.successChance then hasTarget = false return end

    currentOfferDrug = lib.callback.await('qb-drugs:server:getDrugOffer', false)

    if currentOfferDrug == nil then
        exports.qbx_core:Notify(locale('error.no_drugs_left'), 'error')
        return
    end

    SetEntityAsNoLongerNeeded(ped)
    ClearPedTasks(ped)

    local coords = GetEntityCoords(cache.ped, true)
    local pedCoords = GetEntityCoords(ped)
    local pedDist = #(coords - pedCoords)
    TaskGoStraightToCoord(ped, coords.x, coords.y, coords.z, getRobbed <= config.robberyChance and 15.0 or 1.2, -1, 0.0, 0.0)

    while pedDist > 1.5 do
        coords = GetEntityCoords(cache.ped, true)
        pedCoords = GetEntityCoords(ped)
        TaskGoStraightToCoord(ped, coords.x, coords.y, coords.z, getRobbed <= config.robberyChance and 15.0 or 1.2, -1, 0.0, 0.0)
        pedDist = #(coords - pedCoords)
        Wait(100)
    end

    TaskLookAtEntity(ped, cache.ped, 5500.0, 2048, 3)
    TaskTurnPedToFaceEntity(ped, cache.ped, 5500)
    TaskStartScenarioInPlace(ped, 'WORLD_HUMAN_STAND_IMPATIENT_UPRIGHT', 0, false)

    if hasTarget then
        while pedDist < 1.5 and not IsPedDeadOrDying(ped, false) do
            local coords2 = GetEntityCoords(cache.ped, true)
            local pedCoords2 = GetEntityCoords(ped)
            local pedDist2 = #(coords2 - pedCoords2)
            if getRobbed <= config.robberyChance then
                TriggerServerEvent('qb-drugs:server:robCornerDrugs')
                exports.qbx_core:Notify(locale('info.has_been_robbed', currentOfferDrug.amount, currentOfferDrug.chosen.label))
                stealingPed = ped
                stealData = {
                    item = currentOfferDrug.chosen.item,
                    drugType = currentOfferDrug.idx,
                    amount = currentOfferDrug.amount,
                }
                hasTarget = false
                local moveTo = GetEntityCoords(cache.ped)
                local moveToCoords = vec3(moveTo.x + math.random(100, 500), moveTo.y + math.random(100, 500), moveTo.z)
                ClearPedTasksImmediately(ped)
                TaskGoStraightToCoord(ped, moveToCoords.x, moveToCoords.y, moveToCoords.z, 15.0, -1, 0.0, 0.0)
                lastPed[#lastPed + 1] = ped
                robberyPed()
                break
            else
                if pedDist2 < 1.5 and cornerselling then
                    if config.useTarget and not zoneMade then
                        zoneMade = true
                        local options = {
                            {
                                name = 'selldrugs',
                                icon = 'fas fa-hand-holding-dollar',
                                label = locale('info.target_drug_offer', currentOfferDrug.amount, currentOfferDrug.chosen.label, currentOfferDrug.total),
                                onSelect = function()
                                    lastBuyerPed = ped
                                    TriggerServerEvent('qb-drugs:server:sellCornerDrugs')
                                    currentOfferDrug = nil
                                    hasTarget = false
                                    lib.playAnim(cache.ped, 'gestures@f@standing@casual', 'gesture_point', 3.0, 3.0, -1, 49, 0, false, false, false)
                                    Wait(650)
                                    ClearPedTasks(cache.ped)
                                    if ped ~= undercoverPed then
                                        SetPedKeepTask(ped, false)
                                        SetEntityAsNoLongerNeeded(ped)
                                        ClearPedTasksImmediately(ped)
                                    end
                                    lastPed[#lastPed + 1] = ped
                                    exports.ox_target:removeEntity(targetPedSale, optionNamesTargetPed)
                                end,
                            },
                            {
                                name = 'declineoffer',
                                icon = 'fas fa-x',
                                label = locale('info.decline_offer'),
                                onSelect = function()
                                    currentOfferDrug = nil
                                    exports.qbx_core:Notify(locale('error.offer_declined'), 'error')
                                    hasTarget = false
                                    SetPedKeepTask(ped, false)
                                    SetEntityAsNoLongerNeeded(ped)
                                    ClearPedTasksImmediately(ped)
                                    lastPed[#lastPed + 1] = ped
                                    exports.ox_target:removeEntity(targetPedSale, optionNamesTargetPed)
                                end,
                            },
                        }
                        exports.ox_target:addEntity(targetPedSale, options)
                    elseif not config.useTarget then
                        if not textDrawn then
                            textDrawn = true
                            lib.showTextUI(locale('info.drug_offer', currentOfferDrug.amount, currentOfferDrug.chosen.label, currentOfferDrug.total))
                        end
                        if IsControlJustPressed(0, 38) then
                            lib.hideTextUI()
                            textDrawn = false
                            lastBuyerPed = ped
                            TriggerServerEvent('qb-drugs:server:sellCornerDrugs')
                            hasTarget = false
                            lib.playAnim(cache.ped, 'gestures@f@standing@casual', 'gesture_point', 3.0, 3.0, -1, 49, 0, false, false, false)
                            Wait(650)
                            ClearPedTasks(cache.ped)
                            if ped ~= undercoverPed then
                                SetPedKeepTask(ped, false)
                                SetEntityAsNoLongerNeeded(ped)
                                ClearPedTasksImmediately(ped)
                            end
                            lastPed[#lastPed + 1] = ped
                            break
                        end
                        if IsControlJustPressed(0, 47) then
                            lib.hideTextUI()
                            textDrawn = false
                            exports.qbx_core:Notify(locale('error.offer_declined'), 'error')
                            hasTarget = false
                            SetPedKeepTask(ped, false)
                            SetEntityAsNoLongerNeeded(ped)
                            ClearPedTasksImmediately(ped)
                            lastPed[#lastPed + 1] = ped
                            break
                        end
                    end
                else
                    if config.useTarget then
                        zoneMade = false
                        exports.ox_target:removeEntity(targetPedSale, optionNamesTargetPed)
                    else
                        if textDrawn then
                            lib.hideTextUI()
                            textDrawn = false
                        end
                    end
                    hasTarget = false
                    SetPedKeepTask(ped, false)
                    SetEntityAsNoLongerNeeded(ped)
                    ClearPedTasksImmediately(ped)
                    lastPed[#lastPed + 1] = ped
                    break
                end
            end
            Wait(0)
        end
        Wait(math.random(4000, 7000))
    end
end

local function toggleSelling()
    if not cornerselling then
        cornerselling = true
        LocalPlayer.state:set('srpCornerSelling', true, false)
        exports.qbx_core:Notify(locale('info.started_selling_drugs'))
        local startLocation = GetEntityCoords(cache.ped)
        CreateThread(function()
            while cornerselling do
                local coords = GetEntityCoords(cache.ped)
                if not hasTarget then
                    local closestPed = lib.getClosestPed(coords, 15.0)
                    if closestPed ~= nil
                        and not IsPedInAnyVehicle(closestPed, false)
                        and not IsPedDeadOrDying(closestPed, true)
                        and GetPedType(closestPed) ~= 28
                        and not Entity(closestPed).state.srpCrewMember
                        and GetPedGroupIndex(closestPed) ~= GetPedGroupIndex(cache.ped) then
                        sellToPed(closestPed)
                    end
                end
                local startDist = #(startLocation - coords)
                if startDist > 10 then
                    tooFarAway()
                end
                Wait(0)
            end
        end)
    else
        stealingPed = nil
        stealData = {}
        cornerselling = false
        LocalPlayer.state:set('srpCornerSelling', false, false)
        exports.qbx_core:Notify(locale('info.stopped_selling_drugs'))
    end
end

-- Events
RegisterNetEvent('qb-drugs:client:cornerselling', function()
    if CurrentCops >= config.minimumDrugSalePolice then
        local hasDrugs = not not lib.callback.await('qb-drugs:server:getDrugOffer', false)
        if hasDrugs then
            toggleSelling()
        else
            exports.qbx_core:Notify(locale('error.has_no_drugs'), 'error')
        end
    else
        exports.qbx_core:Notify(locale('error.not_enough_police', config.minimumDrugSalePolice), 'error')
    end
end)

RegisterCommand('cornersell', function()
    TriggerEvent('qb-drugs:client:cornerselling')
end, false)
RegisterCommand('selldrugs', function()
    TriggerEvent('qb-drugs:client:cornerselling')
end, false)
TriggerEvent('chat:addSuggestion', '/cornersell', 'Toggle corner selling to nearby pedestrians')
TriggerEvent('chat:addSuggestion', '/selldrugs', 'Toggle corner selling to nearby pedestrians')

RegisterNetEvent('qb-drugs:client:undercoverSting', function()
    if GetInvokingResource() then return end
    cornerselling = false
    LocalPlayer.state:set('srpCornerSelling', false, false)
    hasTarget = false
    currentOfferDrug = nil
    if textDrawn then
        lib.hideTextUI()
        textDrawn = false
    end

    PlaySoundFrontend(-1, 'Beep_Red', 'DLC_HEIST_HACKING_SNAKE_SOUNDS', true)
    local ped = lastBuyerPed
    if not ped or not DoesEntityExist(ped) or IsPedDeadOrDying(ped, true) then return end

    undercoverPed = ped
    SetEntityAsMissionEntity(ped, true, true)
    ClearPedTasksImmediately(ped)
    SetPedDropsWeaponsWhenDead(ped, false)
    SetPedAsCop(ped, true)
    SetPedRelationshipGroupHash(ped, `COP`)
    Entity(ped).state:set('srpUndercoverCop', true, false)
    SetPedArmour(ped, 50)
    SetPedAccuracy(ped, 40)
    SetBlockingOfNonTemporaryEvents(ped, false)
    SetPedFleeAttributes(ped, 0, false)
    SetPedCombatAttributes(ped, 46, true)
    SetPedCombatAttributes(ped, 5, true)
    GiveWeaponToPed(ped, `WEAPON_COMBATPISTOL`, 60, false, true)
    TaskCombatPed(ped, cache.ped, 0, 16)

    local blip = AddBlipForEntity(ped)
    SetBlipSprite(blip, 60)
    SetBlipColour(blip, 3)
    SetBlipScale(blip, 0.8)
    SetBlipFlashes(blip, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentString('Undercover Officer')
    EndTextCommandSetBlipName(blip)

    CreateThread(function()
        local deadline = GetGameTimer() + 45000
        while DoesEntityExist(ped) and not IsPedDeadOrDying(ped, true) and GetGameTimer() < deadline do
            if #(GetEntityCoords(ped) - GetEntityCoords(cache.ped)) > 150.0 then break end
            Wait(1000)
        end
        if DoesBlipExist(blip) then RemoveBlip(blip) end
        if DoesEntityExist(ped) then SetEntityAsNoLongerNeeded(ped) end
        if undercoverPed == ped then undercoverPed = nil end
    end)
end)

RegisterNetEvent('police:SetCopCount', function(amount)
    CurrentCops = amount
end)
