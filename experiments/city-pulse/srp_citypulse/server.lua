-- SPDX-License-Identifier: GPL-3.0-or-later
local lastRead = {}
local enabled = GetConvarInt('srp_flag_cityPulse', 0) == 1
lib.callback.register('srp_citypulse:get', function(source)
    if not enabled or source <= 0 or not GetPlayerName(source) then
        return {enabled=false}
    end
    local now = GetGameTimer()
    local previous = lastRead[source]
    if previous and now >= previous and now - previous < 1500 then
        return {enabled=true, throttled=true}
    end
    lastRead[source] = now
    local slot = math.floor(os.time() / 1800)
    local connections = #GetPlayers()
    return {
        enabled=true,
        activities=SRPCityPulseSelect(slot, connections, function(resource)
            return GetResourceState(resource) == 'started'
        end),
        connected=connections,
    }
end)
AddEventHandler('playerDropped', function() lastRead[source] = nil end)
-- No money, item, identity, progression or database writes.
