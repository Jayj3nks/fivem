if not lib then return end

local shopTypes = {}
local shops = {}
local createBlip = require 'modules.utils.client'.CreateBlip

for shopType, shopData in pairs(lib.load('data.shops') or {} --[[@as table<string, OxShop>]]) do
	local shop = {
		name = shopData.name,
		groups = shopData.groups or shopData.jobs,
		blip = shopData.blip,
		label = shopData.label,
        icon = shopData.icon
	}

	shop.locations = shopData.locations
	if shared.target then
		shop.model = shopData.model
		shop.targets = shopData.targets
	end

	shopTypes[shopType] = shop
	local blip = shop.blip

	if blip then
		blip.name = ('ox_shop_%s'):format(shopType)
		AddTextEntry(blip.name, shop.name or shopType)
	end
end

---@param point CPoint
local function onEnterShop(point)
	if not point.entity then
		local model = lib.requestModel(point.ped)

		if not model then return end

		local entity = CreatePed(0, model, point.coords.x, point.coords.y, point.coords.z, point.heading, false, true)

		if point.scenario then TaskStartScenarioInPlace(entity, point.scenario, 0, true) end

		SetModelAsNoLongerNeeded(model)
		FreezeEntityPosition(entity, true)
		SetEntityInvincible(entity, true)
		SetBlockingOfNonTemporaryEvents(entity, true)

		exports.ox_target:addLocalEntity(entity, {
            {
                icon = point.icon or 'fas fa-shopping-basket',
                label = point.label,
                groups = point.groups,
                onSelect = function()
                    client.openInventory('shop', { id = point.invId, type = point.type })
                end,
                iconColor = point.iconColor,
                distance = point.shopDistance or 2.0
            }
		})

		point.entity = entity
	end
end

local Utils = require 'modules.utils.client'

local function onExitShop(point)
	local entity = point.entity

	if not entity then return end

	exports.ox_target:removeLocalEntity(entity)
	Utils.DeleteEntity(entity)

	point.entity = nil
end

local function hasShopAccess(shop)
	return not shop.groups or client.hasGroup(shop.groups)
end

local activeShopPrompt = nil
local modelShops = {}
local activeModelPrompt = nil
local modelLoopRunning = false

local function hideShopPrompt(key)
	if key == nil or activeShopPrompt == key then
		if activeShopPrompt ~= nil then
			lib.hideTextUI()
			activeShopPrompt = nil
		end
	end
end

local function hideModelPrompt()
	if activeModelPrompt ~= nil then
		lib.hideTextUI()
		activeModelPrompt = nil
	end
end

local function isInteractBlocked()
	return IsNuiFocused() or IsPauseMenuActive() or LocalPlayer.state.invBusy or LocalPlayer.state.isDead or IsPedInAnyVehicle(cache.ped, false)
end

---@param point CPoint
local function nearbyShopPrompt(point)
	if point.marker then
		DrawMarker(point.marker.type, point.coords.x, point.coords.y, point.coords.z, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
			point.marker.scale[1], point.marker.scale[2], point.marker.scale[3],
			---@diagnostic disable-next-line: param-type-mismatch
			point.marker.colour[1], point.marker.colour[2], point.marker.colour[3], 210, false, false, 0, true, false, false, false)
	end

	if point.isClosest and point.currentDistance < (point.interactDist or 2.3) and not isInteractBlocked() then
		if activeShopPrompt ~= point.promptKey then
			activeShopPrompt = point.promptKey
			lib.showTextUI(point.prompt.message, point.prompt.options)
		end

		if IsControlJustReleased(0, 38) then
			hideShopPrompt(point.promptKey)
			CreateThread(function()
				client.openInventory('shop', { id = point.invId, type = point.type })
			end)
		end
	else
		hideShopPrompt(point.promptKey)
	end
end

local function ensureModelPromptLoop()
	if modelLoopRunning then return end
	modelLoopRunning = true

	CreateThread(function()
		while #modelShops > 0 do
			if isInteractBlocked() then
				hideModelPrompt()
				Wait(350)
			else
				local pCoords = GetEntityCoords(cache.ped)
				local closestEntry, closestDist = nil, 2.1

				for i = 1, #modelShops do
					local entry = modelShops[i]
					local obj = GetClosestObjectOfType(pCoords.x, pCoords.y, pCoords.z, closestDist, entry.hash, false, false, false)
					if obj ~= 0 and DoesEntityExist(obj) then
						local dist = #(pCoords - GetEntityCoords(obj))
						if dist < closestDist then
							closestDist = dist
							closestEntry = entry
						end
					end
				end

				if closestEntry then
					if activeModelPrompt ~= closestEntry.type then
						activeModelPrompt = closestEntry.type
						lib.showTextUI(('[E] - %s'):format(closestEntry.label), { icon = closestEntry.icon or 'fas fa-shopping-basket' })
					end
					if IsControlJustReleased(0, 38) then
						local shopType = closestEntry.type
						hideModelPrompt()
						client.openInventory('shop', { type = shopType })
						Wait(300)
					else
						Wait(0)
					end
				else
					hideModelPrompt()
					Wait(450)
				end
			end
		end

		hideModelPrompt()
		modelLoopRunning = false
	end)
end

local function wipeShops()
	hideShopPrompt(nil)
	hideModelPrompt()
	table.wipe(modelShops)

	for i = 1, #shops do
		local shop = shops[i]

		if shop.zoneId then
            exports.ox_target:removeZone(shop.zoneId)
            shop.zoneId = nil
		end

		if shop.promptPoint then
			shop.promptPoint:remove()
			shop.promptPoint = nil
		end

		if shop.remove then
			if shop.entity then onExitShop(shop) end

			shop:remove()
		end

		if shop.blip then
			RemoveBlip(shop.blip)
		end
	end

	table.wipe(shops)
end

local function refreshShops()
	wipeShops()

	local id = 0

	for type, shop in pairs(shopTypes) do
		local blip = shop.blip
		local label = shop.label or locale('open_label', shop.name)

		if shared.target then
			if shop.model then
				if not hasShopAccess(shop) then goto skipLoop end

				exports.ox_target:removeModel(shop.model, shop.name)
				exports.ox_target:addModel(shop.model, {
                    {
                        name = shop.name,
                        icon = shop.icon or 'fas fa-shopping-basket',
                        label = label,
                        onSelect = function()
                            client.openInventory('shop', { type = type })
                        end,
                        distance = 2.5
                    },
				})

				local models = _ENV.type(shop.model) == 'table' and shop.model or { shop.model }
				for m = 1, #models do
					local hash = _ENV.type(models[m]) == 'string' and joaat(models[m]) or models[m]
					modelShops[#modelShops + 1] = {
						type = type,
						label = label,
						icon = shop.icon,
						hash = hash,
					}
				end
				ensureModelPromptLoop()
			elseif shop.targets then
				for i = 1, #shop.targets do
					local target = shop.targets[i]
					local shopid = ('%s-%s'):format(type, i)

					if target.ped then
						id += 1

						shops[id] = lib.points.new({
							coords = target.loc,
							heading = target.heading,
							distance = 60,
							inv = 'shop',
							invId = i,
							type = type,
							blip = blip and hasShopAccess(shop) and createBlip(blip, target.loc),
							ped = target.ped,
							scenario = target.scenario,
							label = label,
							groups = shop.groups,
							icon = shop.icon or 'fas fa-shopping-basket',
							iconColor = target.iconColor,
							onEnter = onEnterShop,
							onExit = onExitShop,
							shopDistance = math.max(target.shopDistance or target.distance or 2.0, 2.8),
						})
					else
						if not hasShopAccess(shop) then goto nextShop end

						-- Expand legacy tight counter boxes so ox_target is reliable without breaking server coords.
						if target.length then
							target.width = math.max(target.width or 1.4, 1.4)
							target.length = math.max(target.length or 1.4, 1.4)
							if target.minZ and target.maxZ and math.abs(target.maxZ - target.minZ) < 1.8 then
								local midZ = (target.minZ + target.maxZ) / 2
								target.minZ = midZ - 0.9
								target.maxZ = midZ + 0.9
							end
						elseif target.size then
							target.size = vec3(
								math.max(target.size.x, 1.4),
								math.max(target.size.y, 1.4),
								math.max(target.size.z, 1.8)
							)
						end
						local interactDist = math.max(target.distance or 2.0, 2.8)
						local promptCoords = (shop.locations and shop.locations[i]) or target.coords or target.loc

						id += 1

						local zoneId = Utils.CreateBoxZone(target, {
                            {
                                name = shopid,
                                icon = shop.icon or 'fas fa-shopping-basket',
                                label = label,
                                groups = shop.groups,
                                onSelect = function()
                                    client.openInventory('shop', { id = i, type = type })
                                end,
                                iconColor = target.iconColor,
                                distance = interactDist
                            }
                        })

						local promptPoint = lib.points.new({
							coords = promptCoords,
							distance = 16,
							interactDist = 2.4,
							promptKey = shopid,
							invId = i,
							type = type,
							marker = client.shopmarker,
							prompt = {
								options = { icon = shop.icon or 'fas fa-shopping-basket' },
								message = ('[E] - %s'):format(label),
							},
							nearby = nearbyShopPrompt,
							onExit = function(self)
								hideShopPrompt(self.promptKey)
							end,
						})

						shops[id] = {
							zoneId = zoneId,
							promptPoint = promptPoint,
							blip = blip and createBlip(blip, target.coords or promptCoords)
						}
					end

					::nextShop::
				end
			end
		elseif shop.locations then
			if not hasShopAccess(shop) then goto skipLoop end
            local shopPrompt = { icon = 'fas fa-shopping-basket' }

			for i = 1, #shop.locations do
				local coords = shop.locations[i]
				id += 1

				shops[id] = lib.points.new(coords, 16, {
					coords = coords,
					distance = 16,
					inv = 'shop',
					invId = i,
					type = type,
                    marker = client.shopmarker,
                    prompt = {
                        options = shop.icon and { icon = shop.icon } or shopPrompt,
                        message = ('**%s**  \n%s'):format(label, locale('interact_prompt', GetControlInstructionalButton(0, 38, true):sub(3)))
                    },
					nearby = Utils.nearbyMarker,
					blip = blip and createBlip(blip, coords)
				})
			end
		end

		::skipLoop::
	end
end

return {
	refreshShops = refreshShops,
	wipeShops = wipeShops,
}
