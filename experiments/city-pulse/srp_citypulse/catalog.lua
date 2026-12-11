-- SPDX-License-Identifier: GPL-3.0-or-later
-- All entries use commands documented in the repository's December 10 playtest.
local catalog = {
    earn = {
        {resource='srp_activities', title='Harvest and sell', description='Free starter farming activity; use the guide to find the market.', command='harvest'},
        {resource='srp_activities', title='Construction shift', description='Free starter construction activity.', command='build'},
        {resource='srp_activities', title='Fishing trip', description='Requires a fishing rod. Follow the activity guide.', command='fish'},
        {resource='srp_activities', title='Quarry run', description='Requires a mining pickaxe.', command='mine'},
        {resource='srp_activities', title='Hunting trip', description='Requires a skinning knife.', command='hunt'},
    },
    explore = {
        {resource='srp_leisure', title='Arcade challenge', description='Try a cabinet and beat your personal best. Existing entry fees apply.', command='arcade'},
        {resource='srp_sports', title='Sports challenge', description='Try bowling, pool, golf, basketball or tennis. Existing fees apply.', command='sports'},
        {resource='srp_rentals', title='Explore the city', description='Find a rental kiosk and take a tour; existing rental fees apply.', command='rentals'},
        {resource='srp_skills', title='Plan your next unlock', description='Review your persistent skills and choose a goal.', command='skills'},
    },
    social = {
        {resource='srp_leisure', title='Meet other citizens', description='Browse the existing community event board; attendance is not guaranteed.', command='events'},
        {resource='srp_venues', title='Visit a social hub', description='Find cafes, clubs and the stage; no event is implied to be active.', command='venues'},
        {resource='srp_venues', title='Discover local music', description='Browse the existing music charts and support artists.', command='charts'},
        {resource='srp_groups', title='Form a crew', description='Invite willing nearby citizens for cooperative activities.', command='crew', minimum=2},
    },
}
local function selectActivities(slot, connected, running)
    local result = {}
    local categories = {'earn','explore','social'}
    for index, category in ipairs(categories) do
        local eligible = {}
        for _, item in ipairs(catalog[category]) do
            if running(item.resource) and connected >= (item.minimum or 1) then
                eligible[#eligible+1] = item
            end
        end
        if #eligible > 0 then
            local item = eligible[(slot + index - 1) % #eligible + 1]
            result[#result+1] = {
                category=category, title=item.title, description=item.description,
                command=item.command,
            }
        end
    end
    return result
end
SRPCityPulseSelect = selectActivities
