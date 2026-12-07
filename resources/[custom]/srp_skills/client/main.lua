-- Command-driven /skills UI via ox_lib (0.00 ms idle — zero tick loops).

local function openSkillsMenu()
    local list = lib.callback.await('srp_skills:getAll', false)
    if type(list) ~= 'table' then return end

    local options = {}
    for i = 1, #list do
        local s = list[i]
        local xpText = s.nextThreshold
            and ('%d / %d XP'):format(s.xp, s.nextThreshold)
            or ('%d XP (MAX)'):format(s.xp)
        options[#options + 1] = {
            title = ('%s — Level %d / %d'):format(s.label, s.level, s.maxLevel),
            description = ('%s | Bonus: +%.1f%% | %s'):format(xpText, s.bonusPct, s.desc),
            icon = s.icon or 'star',
            progress = s.progressPct,
            colorScheme = s.level >= s.maxLevel and 'yellow' or 'teal',
            readOnly = true,
        }
    end

    lib.registerContext({
        id = 'srp_skills_menu',
        title = 'Character Skills & Progression',
        options = options,
    })
    lib.showContext('srp_skills_menu')
end

RegisterCommand(SRPSkillsConfig.command, openSkillsMenu, false)
TriggerEvent('chat:addSuggestion', '/' .. SRPSkillsConfig.command, 'View your skill levels, XP progress, and payout bonuses')
