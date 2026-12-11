-- luacheck: globals DEATH_STATE_STATE_BAG
local config = require 'config.client'
local sharedConfig = require 'config.shared'
local doctorCount = 0

local function getDoctorCount()
    return lib.callback.await('qbx_ambulancejob:server:getNumDoctors')
end

local function displayRespawnText()
    local deathTime = exports.qbx_medical:GetDeathTime()
    if deathTime > 0 and doctorCount > 0 then
        qbx.drawText2d({ text = locale('info.respawn_txt', math.ceil(deathTime)), coords = vec2(1.0, 1.44), scale = 0.6 })
    else
        qbx.drawText2d({
            text = locale('info.respawn_revive', exports.qbx_medical:GetRespawnHoldTimeDeprecated(), sharedConfig.checkInCost),
            coords = vec2(1.0, 1.44),
            scale = 0.6
        })
    end
end

---@param ped number
local function playDeadAnimation(ped)
    if IsInHospitalBed then
        if not IsEntityPlayingAnim(ped, InBedDict, InBedAnim, 3) then
            lib.playAnim(ped, InBedDict, InBedAnim, 1.0, 1.0, -1, 1, 0, false, false, false)
        end
    else
        exports.qbx_medical:PlayDeadAnimation()
    end
end

local handleRequestingEms

---@param ped number
local function handleDead(ped)
    if not IsInHospitalBed then
        displayRespawnText()
        if doctorCount == 0 and sharedConfig.aiEms and sharedConfig.aiEms.enabled then
            handleRequestingEms()
        end
    end

    playDeadAnimation(ped)
end

local requestingAiEms = false

---Player is able to send a notification to EMS (or dispatch AI EMS when 0 human EMS are on duty)
handleRequestingEms = function()
    if doctorCount == 0 and sharedConfig.aiEms and sharedConfig.aiEms.enabled then
        if not EmsNotified then
            qbx.drawText2d({ text = ('PRESS [~r~G~s~] TO CALL AI EMS ($~g~%d~s~)'):format(sharedConfig.aiEms.cost), coords = vec2(1.0, 1.40), scale = 0.6 })
            if not requestingAiEms and IsControlPressed(0, 47) then
                requestingAiEms = true
                CreateThread(function()
                    local res = lib.callback.await('qbx_ambulancejob:server:requestAiEms', false)
                    if res and res.ok then
                        EmsNotified = true
                    else
                        Wait(1500)
                    end
                    requestingAiEms = false
                end)
            end
        else
            qbx.drawText2d({ text = 'AI EMS IS ON THE WAY...', coords = vec2(1.0, 1.40), scale = 0.6 })
        end
        return
    end

    if not EmsNotified then
        qbx.drawText2d({ text = locale('info.request_help'), coords = vec2(1.0, 1.40), scale = 0.6 })
        if IsControlJustPressed(0, 47) then
            TriggerServerEvent('hospital:server:ambulanceAlert', locale('info.civ_down'))
            EmsNotified = true
        end
    else
        qbx.drawText2d({ text = locale('info.help_requested'), coords = vec2(1.0, 1.40), scale = 0.6 })
    end
end

local function handleLastStand()
    local laststandTime = exports.qbx_medical:GetLaststandTime()
    if doctorCount == 0 and sharedConfig.aiEms and sharedConfig.aiEms.enabled then
        qbx.drawText2d({ text = locale('info.bleed_out', math.ceil(laststandTime)), coords = vec2(1.0, 1.44), scale = 0.6 })
        handleRequestingEms()
    elseif laststandTime > config.laststandTimer or doctorCount == 0 then
        qbx.drawText2d({ text = locale('info.bleed_out', math.ceil(laststandTime)), coords = vec2(1.0, 1.44), scale = 0.6 })
    else
        qbx.drawText2d({ text = locale('info.bleed_out_help', math.ceil(laststandTime)), coords = vec2(1.0, 1.44), scale = 0.6 })
        handleRequestingEms()
    end
end

local deathStateCfg = require("@qbx_medical.config.shared").deathState
local deathState = LocalPlayer.state[DEATH_STATE_STATE_BAG] or deathStateCfg.ALIVE

local running = false
local function stateLoop()
    if running then return end
    running = true
    doctorCount = getDoctorCount()
    local lastUpdate = GetGameTimer()
    while deathState == deathStateCfg.LAST_STAND or deathState == deathStateCfg.DEAD do
        if deathState == deathStateCfg.LAST_STAND then
            handleLastStand()
        end
        if deathState == deathStateCfg.DEAD then
            handleDead(cache.ped)
        end
        local currentTime = GetGameTimer()
        if (currentTime - lastUpdate) > 60000 then
            doctorCount = getDoctorCount()
            lastUpdate = currentTime
        end
        Wait(0)
    end
    running = false
end

AddStateBagChangeHandler(DEATH_STATE_STATE_BAG, ('player:%s'):format(cache.serverId), function(_, _, value)
    deathState = value
    if (value == deathStateCfg.LAST_STAND) or (value == deathStateCfg.DEAD) then
        CreateThread(stateLoop)
    end
end)

-- A resource restart does not replay existing state bags.
CreateThread(stateLoop)
