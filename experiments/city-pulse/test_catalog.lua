-- SPDX-License-Identifier: GPL-3.0-or-later
-- Run from repository root: lua experiments/city-pulse/test_catalog.lua
dofile('experiments/city-pulse/srp_citypulse/catalog.lua')
local checks = 0
local function check(value, message)
    assert(value, message)
    checks = checks + 1
end
local all = function() return true end
local none = function() return false end
local seen = {}
for slot=0,59 do
    local solo = SRPCityPulseSelect(slot,1,all)
    check(#solo == 3,'all categories should be available')
    local categories = {}
    for _, entry in ipairs(solo) do
        check(not categories[entry.category],'unique categories')
        categories[entry.category] = true
        check(entry.command ~= 'crew','solo excludes crew')
        seen[entry.command] = true
    end
    local group = SRPCityPulseSelect(slot,2,all)
    if group[3].command == 'crew' then seen.crew = true end
end
check(seen.crew,'crew appears with multiple connections')
check(seen.harvest and seen.mine and seen.sports and seen.charts,'rotation covers activities')
check(#SRPCityPulseSelect(0,1,none) == 0,'missing resources filtered')
local limited = SRPCityPulseSelect(0,1,function(r) return r == 'srp_activities' end)
check(#limited == 1 and limited[1].category == 'earn','only available category')
local zero = SRPCityPulseSelect(0,0,all)
check(#zero == 0,'no connections')
print(('City Pulse catalog: %d assertions passed'):format(checks))
