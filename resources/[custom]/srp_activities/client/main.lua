-- Zone- and command-driven client for srp_activities (0.00 ms idle — zero tick loops).

local busy = false
local createdBlips = {}
local createdZones = {}

local function addBlip(coords, sprite, color, scale, label)
    local b = AddBlipForCoord(coords.x, coords.y, coords.z)
    SetBlipSprite(b, sprite)
    SetBlipColour(b, color)
    SetBlipScale(b, scale or 0.7)
    SetBlipAsShortRange(b, true)
    BeginTextCommandSetBlipName('STRING')
    AddTextComponentSubstringPlayerName(label)
    EndTextCommandSetBlipName(b)
    createdBlips[#createdBlips + 1] = b
end

local function setGps(coords, label)
    SetNewWaypoint(coords.x + 0.0, coords.y + 0.0)
    lib.notify({ title = 'GPS Set', description = label, type = 'inform' })
end

local function runGather(activityId)
    if busy then return end
    local act = SRPActivitiesConfig.activities[activityId]
    if not act then return end

    local check = lib.callback.await('srp_activities:canGather', false, activityId)
    if not check or not check.ok then
        lib.notify({ title = act.label, description = (check and check.message) or 'Cannot start here.', type = 'error' })
        return
    end

    busy = true
    local ped = cache and cache.ped or PlayerPedId()
    if act.scenario then
        TaskStartScenarioInPlace(ped, act.scenario, 0, true)
    end

    local passedCheck = true
    if act.skillCheck and #act.skillCheck > 0 then
        passedCheck = lib.skillCheck(act.skillCheck, { 'w', 'a', 's', 'd' })
    end

    if passedCheck then
        local done = lib.progressBar({
            duration = act.durationMs or 4500,
            label = act.actionLabel or ('Working ' .. act.label .. '...'),
            useWhileDead = false,
            canCancel = true,
            disable = { move = true, car = true, combat = true },
        })
        if done then
            local res = lib.callback.await('srp_activities:completeGather', false, activityId)
            lib.notify({
                title = act.label,
                description = (res and res.message) or 'Nothing found.',
                type = (res and res.ok) and (res.rare and 'warning' or 'success') or 'error',
            })
        end
    else
        lib.notify({ title = act.label, description = 'Missed the timing — try again!', type = 'error' })
    end

    ClearPedTasks(ped)
    busy = false
end

local function openToolShopMenu()
    local options = {}
    for id, def in pairs(SRPActivitiesConfig.tools) do
        options[#options + 1] = {
            title = ('Buy %s — $%d'):format(def.label, def.price),
            icon = def.icon or 'toolbox',
            onSelect = function()
                local res = lib.callback.await('srp_activities:buyTool', false, id)
                lib.notify({ title = 'Outfitter', description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
            end,
        }
    end
    lib.registerContext({ id = 'srp_activities_tools', title = 'Outdoor Outfitter & Tools', options = options })
    lib.showContext('srp_activities_tools')
end

local function openChallengesMenu()
    local data = lib.callback.await('srp_activities:getChallenges', false)
    if not data or not data.enabled then
        lib.notify({ title = 'Career Challenges', description = (data and data.message) or 'Currently disabled.', type = 'inform' })
        return
    end
    if data.throttled then return end
    local options = {}
    for i = 1, #(data.challenges or {}) do
        local ch = data.challenges[i]
        local ready = (ch.progress >= ch.target) and not ch.claimed
        local tag = ch.claimed and '[CLAIMED] ' or (ready and '[CLAIM] ' or '')
        options[#options + 1] = {
            title = ('%s[%s] %s (%d/%d)'):format(tag, ch.period:upper(), ch.label, ch.progress, ch.target),
            description = ('%s | Reward: $%d bank + %d %s XP'):format(ch.description, ch.rewardBank, ch.rewardXp, ch.skill),
            icon = ch.claimed and 'circle-check' or (ready and 'gift' or 'bullseye'),
            iconColor = ch.claimed and '#40c057' or (ready and '#fab005' or nil),
            readOnly = not ready,
            onSelect = ready and function()
                local r = lib.callback.await('srp_activities:claimChallenge', false, ch.id)
                lib.notify({ title = 'Career Challenges', description = (r and r.message) or 'Done.', type = (r and r.ok) and 'success' or 'error' })
                openChallengesMenu()
            end or nil,
        }
    end
    for i = 1, #(data.milestones or {}) do
        local m = data.milestones[i]
        options[#options + 1] = {
            title = ('Gear Tier — %s: %s (Lv.%d)'):format(m.activity, m.tier, m.level),
            description = ('Rare discovery bonus multiplier: %.2fx (unlocks at Lv.3 / Lv.6 / Lv.9).'):format(m.rareMult),
            icon = 'award',
            readOnly = true,
        }
    end
    lib.registerContext({ id = 'srp_activities_challenges', title = 'Daily & Weekly Challenges', menu = 'srp_activities_dir', options = options })
    lib.showContext('srp_activities_challenges')
end

local function openActivitiesDirectory()
    local options = {}
    local flagOk, expOn = pcall(function()
        return exports.srp_config and exports.srp_config:GetFeatureFlag(SRPActivitiesConfig.expansionFlag or 'civilianExpansionEnabled')
    end)
    if flagOk and expOn == true then
        options[#options + 1] = {
            title = 'Daily & Weekly Challenges / Gear Tiers',
            description = 'View bonus career quotas and Lv.3 / Lv.6 / Lv.9 rare-find specializations.',
            icon = 'trophy',
            arrow = true,
            onSelect = openChallengesMenu,
        }
    end
    options[#options + 1] = {
        title = 'Outfitter / Buy Tools (GPS)',
        description = 'Fishing Rod ($350), Mining Pickaxe ($450), Skinning Knife ($400). Farming & Construction are FREE!',
        icon = 'toolbox',
        onSelect = function()
            local shop = SRPActivitiesConfig.toolShops[1]
            setGps(shop.coords, shop.label)
        end,
    }
    for id, act in pairs(SRPActivitiesConfig.activities) do
        options[#options + 1] = {
            title = ('%s  (/%s)'):format(act.label, act.command),
            description = ('Zone: %s | Buyer: %s'):format(act.zones[1].label, act.buyer.label),
            icon = act.icon,
            arrow = true,
            onSelect = function()
                local sub = {
                    {
                        title = ('Start %s here'):format(act.label),
                        icon = 'play',
                        onSelect = function() runGather(id) end,
                    },
                    {
                        title = ('Sell All at %s'):format(act.buyer.label),
                        icon = 'dollar-sign',
                        onSelect = function()
                            local res = lib.callback.await('srp_activities:sellAll', false, id)
                            lib.notify({ title = act.buyer.label, description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                        end,
                    },
                    {
                        title = ('Set GPS -> Buyer: %s'):format(act.buyer.label),
                        icon = 'location-dot',
                        onSelect = function() setGps(act.buyer.coords, act.buyer.label) end,
                    },
                }
                for zi = 1, #act.zones do
                    local z = act.zones[zi]
                    sub[#sub + 1] = {
                        title = ('Set GPS -> %s'):format(z.label),
                        icon = 'map-pin',
                        onSelect = function() setGps(z.coords, z.label) end,
                    }
                end
                lib.registerContext({ id = 'srp_act_sub_' .. id, title = act.label, menu = 'srp_activities_dir', options = sub })
                lib.showContext('srp_act_sub_' .. id)
            end,
        }
    end
    lib.registerContext({ id = 'srp_activities_dir', title = 'Outdoor Activities & Buyers', options = options })
    lib.showContext('srp_activities_dir')
end

CreateThread(function()
    -- Map blips & ox_target sphere zones (zero polling loops)
    for i = 1, #SRPActivitiesConfig.toolShops do
        local shop = SRPActivitiesConfig.toolShops[i]
        addBlip(shop.coords, 566, 5, 0.65, shop.label)
        local zid = exports.ox_target:addSphereZone({
            coords = shop.coords,
            radius = 2.5,
            options = {
                {
                    name = 'srp_toolshop_' .. i,
                    icon = 'fa-solid fa-toolbox',
                    label = 'Browse Outdoor Tools',
                    onSelect = openToolShopMenu,
                },
            },
        })
        if zid then createdZones[#createdZones + 1] = zid end
    end

    for id, act in pairs(SRPActivitiesConfig.activities) do
        for zi = 1, #act.zones do
            local z = act.zones[zi]
            addBlip(z.coords, act.blip.sprite, act.blip.color, act.blip.scale, z.label)
        end
        addBlip(act.buyer.coords, act.buyer.blip.sprite, act.buyer.blip.color, act.buyer.blip.scale, act.buyer.label)
        local bzid = exports.ox_target:addSphereZone({
            coords = act.buyer.coords,
            radius = 2.8,
            options = {
                {
                    name = 'srp_buyer_' .. id,
                    icon = 'fa-solid fa-dollar-sign',
                    label = ('Sell %s Haul'):format(act.label),
                    onSelect = function()
                        local res = lib.callback.await('srp_activities:sellAll', false, id)
                        lib.notify({ title = act.buyer.label, description = res and res.message or 'Done', type = res and res.ok and 'success' or 'error' })
                    end,
                },
            },
        })
        if bzid then createdZones[#createdZones + 1] = bzid end

        RegisterCommand(act.command, function() runGather(id) end, false)
        TriggerEvent('chat:addSuggestion', '/' .. act.command, ('Start %s (inside a marked %s zone)'):format(act.label:lower(), act.label:lower()))
    end
end)

RegisterCommand(SRPActivitiesConfig.menuCommand, openActivitiesDirectory, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPActivitiesConfig.menuCommand, 'GPS & menus for Fishing, Mining, Farming, Hunting, Construction & Tools')

AddEventHandler('onResourceStop', function(res)
    if res ~= GetCurrentResourceName() then return end
    for i = 1, #createdZones do
        pcall(function() exports.ox_target:removeZone(createdZones[i]) end)
    end
    for i = 1, #createdBlips do
        if DoesBlipExist(createdBlips[i]) then RemoveBlip(createdBlips[i]) end
    end
end)
