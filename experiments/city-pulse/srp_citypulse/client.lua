-- SPDX-License-Identifier: GPL-3.0-or-later
local allowed = {harvest=true,build=true,fish=true,mine=true,hunt=true,arcade=true,sports=true,rentals=true,skills=true,events=true,venues=true,charts=true,crew=true}
local pending = false
RegisterCommand('citypulse', function()
    if pending then return end
    pending = true
    local ok, data = pcall(lib.callback.await, 'srp_citypulse:get', false)
    pending = false
    if not ok or not data or not data.enabled then
        return lib.notify({description='City Pulse is currently unavailable.', type='inform'})
    end
    if data.throttled then return end
    local options = {}
    for _, entry in ipairs(data.activities or {}) do
        local command = entry.command
        if allowed[command] then
            options[#options+1] = {
                title=entry.title,
                description=entry.category .. ' | ' .. entry.description .. ' (/' .. command .. ')',
                onSelect=function() ExecuteCommand(command) end,
            }
        end
    end
    if #options == 0 then
        options[1] = {title='No highlights available', description='Use the existing city guide (/guide).', disabled=true}
    end
    lib.registerContext({
        id='srp_citypulse_board',
        title=('City Pulse | %d connections'):format(data.connected or 0),
        options=options,
    })
    lib.showContext('srp_citypulse_board')
end, false)
AddEventHandler('onResourceStop', function(resource)
    if resource == GetCurrentResourceName() and lib.getOpenContextMenu() == 'srp_citypulse_board' then
        lib.hideContext(false)
    end
end)
