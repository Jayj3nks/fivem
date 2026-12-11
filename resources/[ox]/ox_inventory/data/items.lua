return {
    ['testburger'] = {
        label = 'Test Burger',
        weight = 220,
        degrade = 60,
        client = {
            image = 'burger_chicken.png',
            status = { hunger = 200000 },
            anim = 'eating',
            prop = 'burger',
            usetime = 2500,
            export = 'ox_inventory_examples.testburger'
        },
        server = {
            export = 'ox_inventory_examples.testburger',
            test = 'what an amazingly delicious burger, amirite?'
        },
        buttons = {
            {
                label = 'Lick it',
                action = function(slot)
                    print('You licked the burger')
                end
            },
            {
                label = 'Squeeze it',
                action = function(slot)
                    print('You squeezed the burger :(')
                end
            },
            {
                label = 'What do you call a vegan burger?',
                group = 'Hamburger Puns',
                action = function(slot)
                    print('A misteak.')
                end
            },
            {
                label = 'What do frogs like to eat with their hamburgers?',
                group = 'Hamburger Puns',
                action = function(slot)
                    print('French flies.')
                end
            },
            {
                label = 'Why were the burger and fries running?',
                group = 'Hamburger Puns',
                action = function(slot)
                    print('Because they\'re fast food.')
                end
            }
        },
        consume = 0.3
    },

    ['bandage'] = {
        label = 'Bandage',
        weight = 115,
    },

    ['burger'] = {
        label = 'Burger',
        weight = 220,
        client = {
            status = { hunger = 200000 },
            anim = 'eating',
            prop = 'burger',
            usetime = 2500,
            notification = 'You ate a delicious burger'
        },
    },

    ['sprunk'] = {
        label = 'Sprunk',
        weight = 350,
        client = {
            status = { thirst = 200000 },
            anim = { dict = 'mp_player_intdrink', clip = 'loop_bottle' },
            prop = { model = `prop_ld_can_01`, pos = vec3(0.01, 0.01, 0.06), rot = vec3(5.0, 5.0, -180.5) },
            usetime = 2500,
            notification = 'You quenched your thirst with a sprunk'
        }
    },

    ['parachute'] = {
        label = 'Parachute',
        weight = 8000,
        stack = false,
        client = {
            anim = { dict = 'clothingshirt', clip = 'try_shirt_positive_d' },
            usetime = 1500
        }
    },

    ['garbage'] = {
        label = 'Garbage',
    },

    ['paperbag'] = {
        label = 'Paper Bag',
        weight = 1,
        stack = false,
        close = false,
        consume = 0
    },

    ['panties'] = {
        label = 'Knickers',
        weight = 10,
        consume = 0,
        client = {
            status = { thirst = -100000, stress = -25000 },
            anim = { dict = 'mp_player_intdrink', clip = 'loop_bottle' },
            prop = { model = `prop_cs_panties_02`, pos = vec3(0.03, 0.0, 0.02), rot = vec3(0.0, -13.5, -1.5) },
            usetime = 2500,
        }
    },

    ['lockpick'] = {
        label = 'Lockpick',
        weight = 160,
    },

    ['phone'] = {
        label = 'Phone',
        weight = 190,
        stack = false,
        consume = 0,
        client = {
            add = function(total)
                if total > 0 then
                    pcall(function() return exports.npwd:setPhoneDisabled(false) end)
                end
            end,

            remove = function(total)
                if total < 1 then
                    pcall(function() return exports.npwd:setPhoneDisabled(true) end)
                end
            end
        }
    },

    ['mustard'] = {
        label = 'Mustard',
        weight = 500,
        client = {
            status = { hunger = 25000, thirst = 25000 },
            anim = { dict = 'mp_player_intdrink', clip = 'loop_bottle' },
            prop = { model = `prop_food_mustard`, pos = vec3(0.01, 0.0, -0.07), rot = vec3(1.0, 1.0, -1.5) },
            usetime = 2500,
            notification = 'You... drank mustard'
        }
    },

    ['water'] = {
        label = 'Water',
        weight = 500,
        client = {
            status = { thirst = 200000 },
            anim = { dict = 'mp_player_intdrink', clip = 'loop_bottle' },
            prop = { model = `prop_ld_flow_bottle`, pos = vec3(0.03, 0.03, 0.02), rot = vec3(0.0, 0.0, -1.5) },
            usetime = 2500,
            cancel = true,
            notification = 'You drank some refreshing water'
        }
    },

    ['armour'] = {
        label = 'Bulletproof Vest',
        weight = 3000,
        stack = false,
        client = {
            anim = { dict = 'clothingshirt', clip = 'try_shirt_positive_d' },
            usetime = 3500
        }
    },

    ['clothing'] = {
        label = 'Clothing',
        consume = 0,
    },

    ['money'] = {
        label = 'Money',
    },

    ['black_money'] = {
        label = 'Dirty Money',
    },

    ['id_card'] = {
        label = 'Identification Card',
    },

    ['driver_license'] = {
        label = 'Drivers License',
    },

    ['weaponlicense'] = {
        label = 'Weapon License',
    },

    ['lawyerpass'] = {
        label = 'Lawyer Pass',
    },

    ['radio'] = {
        label = 'Radio',
        weight = 1000,
        allowArmed = true,
        consume = 0,
        client = {
            event = 'mm_radio:client:use'
        }
    },

    ['jammer'] = {
        label = 'Radio Jammer',
        weight = 10000,
        allowArmed = true,
        client = {
            event = 'mm_radio:client:usejammer'
        }
    },

    ['radiocell'] = {
        label = 'AAA Cells',
        weight = 1000,
        stack = true,
        allowArmed = true,
        client = {
            event = 'mm_radio:client:recharge'
        }
    },

    ['advancedlockpick'] = {
        label = 'Advanced Lockpick',
        weight = 500,
    },

    ['screwdriverset'] = {
        label = 'Screwdriver Set',
        weight = 500,
    },

    ['electronickit'] = {
        label = 'Electronic Kit',
        weight = 500,
    },

    ['cleaningkit'] = {
        label = 'Cleaning Kit',
        weight = 500,
    },

    ['repairkit'] = {
        label = 'Repair Kit',
        weight = 2500,
    },

    ['advancedrepairkit'] = {
        label = 'Advanced Repair Kit',
        weight = 4000,
    },

    ['diamond'] = {
        label = 'Diamond',
        weight = 1500,
    },

    ['diamond_ring'] = {
        label = 'Diamond Ring',
        weight = 1500,
    },

    ['rolex'] = {
        label = 'Golden Watch',
        weight = 1500,
    },

    ['goldbar'] = {
        label = 'Gold Bar',
        weight = 1500,
    },

    ['goldchain'] = {
        label = 'Golden Chain',
        weight = 1500,
    },

    ['10kgoldchain'] = {
        label = '10k Gold Chain',
        weight = 1500,
    },

    ['crack_baggy'] = {
        label = 'Crack Baggy',
        weight = 100,
    },

    ['cokebaggy'] = {
        label = 'Bag of Coke',
        weight = 100,
    },

    ['coke_brick'] = {
        label = 'Coke Brick',
        weight = 2000,
    },

    ['coke_small_brick'] = {
        label = 'Coke Package',
        weight = 1000,
    },

    ['xtcbaggy'] = {
        label = 'Bag of Ecstasy',
        weight = 100,
    },

    ['meth'] = {
        label = 'Methamphetamine',
        weight = 100,
    },

    ['oxy'] = {
        label = 'Oxycodone',
        weight = 100,
    },

    ['weed_ak47'] = {
        label = 'AK47 2g',
        weight = 200,
    },

    ['weed_ak47_seed'] = {
        label = 'AK47 Seed',
        weight = 1,
    },

    ['weed_skunk'] = {
        label = 'Skunk 2g',
        weight = 200,
    },

    ['weed_skunk_seed'] = {
        label = 'Skunk Seed',
        weight = 1,
    },

    ['weed_amnesia'] = {
        label = 'Amnesia 2g',
        weight = 200,
    },

    ['weed_amnesia_seed'] = {
        label = 'Amnesia Seed',
        weight = 1,
    },

    ['weed_og-kush'] = {
        label = 'OGKush 2g',
        weight = 200,
    },

    ['weed_og-kush_seed'] = {
        label = 'OGKush Seed',
        weight = 1,
    },

    ['weed_white-widow'] = {
        label = 'OGKush 2g',
        weight = 200,
    },

    ['weed_white-widow_seed'] = {
        label = 'White Widow Seed',
        weight = 1,
    },

    ['weed_purple-haze'] = {
        label = 'Purple Haze 2g',
        weight = 200,
    },

    ['weed_purple-haze_seed'] = {
        label = 'Purple Haze Seed',
        weight = 1,
    },

    ['weed_brick'] = {
        label = 'Weed Brick',
        weight = 2000,
    },

    ['weed_nutrition'] = {
        label = 'Plant Fertilizer',
        weight = 2000,
    },

    ['joint'] = {
        label = 'Joint',
        weight = 200,
    },

    ['rolling_paper'] = {
        label = 'Rolling Paper',
        weight = 0,
    },

    ['empty_weed_bag'] = {
        label = 'Empty Weed Bag',
        weight = 0,
    },

    ['firstaid'] = {
        label = 'First Aid',
        weight = 2500,
    },

    ['ifaks'] = {
        label = 'Individual First Aid Kit',
        weight = 2500,
    },

    ['painkillers'] = {
        label = 'Painkillers',
        weight = 400,
    },

    ['firework1'] = {
        label = '2Brothers',
        weight = 1000,
    },

    ['firework2'] = {
        label = 'Poppelers',
        weight = 1000,
    },

    ['firework3'] = {
        label = 'WipeOut',
        weight = 1000,
    },

    ['firework4'] = {
        label = 'Weeping Willow',
        weight = 1000,
    },

    ['steel'] = {
        label = 'Steel',
        weight = 100,
    },

    ['rubber'] = {
        label = 'Rubber',
        weight = 100,
    },

    ['metalscrap'] = {
        label = 'Metal Scrap',
        weight = 100,
    },

    ['iron'] = {
        label = 'Iron',
        weight = 100,
    },

    ['copper'] = {
        label = 'Copper',
        weight = 100,
    },

    ['aluminum'] = {
        label = 'Aluminium',
        weight = 100,
    },

    ['plastic'] = {
        label = 'Plastic',
        weight = 100,
    },

    ['glass'] = {
        label = 'Glass',
        weight = 100,
    },

    ['gatecrack'] = {
        label = 'Gatecrack',
        weight = 1000,
    },

    ['cryptostick'] = {
        label = 'Crypto Stick',
        weight = 100,
    },

    ['trojan_usb'] = {
        label = 'Trojan USB',
        weight = 100,
    },

    ['toaster'] = {
        label = 'Toaster',
        weight = 5000,
    },

    ['small_tv'] = {
        label = 'Small TV',
        weight = 100,
    },

    ['security_card_01'] = {
        label = 'Security Card A',
        weight = 100,
    },

    ['security_card_02'] = {
        label = 'Security Card B',
        weight = 100,
    },

    ['drill'] = {
        label = 'Drill',
        weight = 5000,
    },

    ['thermite'] = {
        label = 'Thermite',
        weight = 1000,
    },

    ['diving_gear'] = {
        label = 'Diving Gear',
        weight = 30000,
    },

    ['diving_fill'] = {
        label = 'Diving Tube',
        weight = 3000,
    },

    ['antipatharia_coral'] = {
        label = 'Antipatharia',
        weight = 1000,
    },

    ['dendrogyra_coral'] = {
        label = 'Dendrogyra',
        weight = 1000,
    },

    ['jerry_can'] = {
        label = 'Jerrycan',
        weight = 3000,
    },

    ['nitrous'] = {
        label = 'Nitrous',
        weight = 1000,
    },

    ['wine'] = {
        label = 'Wine',
        weight = 500,
    },

    ['grape'] = {
        label = 'Grape',
        weight = 10,
    },

    ['grapejuice'] = {
        label = 'Grape Juice',
        weight = 200,
    },

    ['coffee'] = {
        label = 'Coffee',
        weight = 200,
    },

    ['vodka'] = {
        label = 'Vodka',
        weight = 500,
    },

    ['whiskey'] = {
        label = 'Whiskey',
        weight = 200,
    },

    ['beer'] = {
        label = 'Beer',
        weight = 200,
    },

    ['sandwich'] = {
        label = 'Sandwich',
        weight = 200,
    },

    ['walking_stick'] = {
        label = 'Walking Stick',
        weight = 1000,
    },

    ['lighter'] = {
        label = 'Lighter',
        weight = 200,
    },

    ['binoculars'] = {
        label = 'Binoculars',
        weight = 800,
    },

    ['stickynote'] = {
        label = 'Sticky Note',
        weight = 0,
    },

    ['empty_evidence_bag'] = {
        label = 'Empty Evidence Bag',
        weight = 200,
    },

    ['filled_evidence_bag'] = {
        label = 'Filled Evidence Bag',
        weight = 200,
    },

    ['harness'] = {
        label = 'Harness',
        weight = 200,
    },

    ['handcuffs'] = {
        label = 'Handcuffs',
        weight = 200,
    },

    -- BEGIN SRP CUSTOM ITEMS (managed by scripts/merge-ox-items.py)
    -- Every item maps client.image to a verified PNG inside ox_inventory/web/images/.
    ['srp_fishingrod'] = {
        label = 'Fishing Rod',
        weight = 1200,
        stack = false,
        close = true,
        client = { image = 'fishingrod.png' },
        description = 'Sturdy fiberglass rod for pier, lake, and ocean fishing.',
    },
    ['srp_pickaxe'] = {
        label = 'Mining Pickaxe',
        weight = 2200,
        stack = false,
        close = true,
        client = { image = 'WEAPON_HAMMER.png' },
        description = 'Heavy steel pickaxe for mining quarry rock nodes.',
    },
    ['srp_huntingknife'] = {
        label = 'Skinning Knife',
        weight = 600,
        stack = false,
        close = true,
        client = { image = 'WEAPON_KNIFE.png' },
        description = 'Field-dressing blade used in the Paleto/Chiliad hunting zone.',
    },
    -- Fishing loot
    ['srp_bass'] = { label = 'Largemouth Bass', weight = 450, stack = true, client = { image = 'fish.png' }, description = 'Fresh catch — sell at the Fish Market.' },
    ['srp_trout'] = { label = 'Rainbow Trout', weight = 400, stack = true, client = { image = 'fish.png' }, description = 'Freshwater trout — sell at the Fish Market.' },
    ['srp_salmon'] = { label = 'Pacific Salmon', weight = 650, stack = true, client = { image = 'fish.png' }, description = 'Prized salmon — high price at the Fish Market.' },
    ['srp_golden_carp'] = { label = 'Golden Carp', weight = 800, stack = true, client = { image = 'fishbait.png' }, description = 'Rare gleaming catch! Worth big cash at the Fish Market.' },
    -- Mining loot (also usable at the srp_underworld crafting bench)
    ['srp_stone'] = { label = 'Raw Stone', weight = 500, stack = true, client = { image = 'scrapmetal.png' }, description = 'Common quarry stone.' },
    ['srp_copper_ore'] = { label = 'Copper Ore', weight = 600, stack = true, client = { image = 'copper.png' }, description = 'Unrefined copper ore.' },
    ['srp_iron_ore'] = { label = 'Iron Ore', weight = 700, stack = true, client = { image = 'iron.png' }, description = 'Dense iron ore.' },
    ['srp_silver_ore'] = { label = 'Silver Ore', weight = 650, stack = true, client = { image = 'steel.png' }, description = 'Gleaming silver ore.' },
    ['srp_uncut_diamond'] = { label = 'Uncut Diamond', weight = 250, stack = true, client = { image = 'diamond_ring.png' }, description = 'Rare gem unearthed from the Davis Quartz Quarry.' },
    -- Farming loot
    ['srp_wheat'] = { label = 'Wheat Bundle', weight = 300, stack = true, client = { image = 'weed_nutrition.png' }, description = 'Freshly harvested Grapeseed wheat.' },
    ['srp_tomato'] = { label = 'Heirloom Tomatoes', weight = 250, stack = true, client = { image = 'grape.png' }, description = 'Vine-ripened tomatoes.' },
    ['srp_corn'] = { label = 'Sweet Corn', weight = 300, stack = true, client = { image = 'mustard.png' }, description = 'Golden ears of corn.' },
    ['srp_pumpkin'] = { label = 'Prize Pumpkin', weight = 700, stack = true, client = { image = 'paperbag.png' }, description = 'Heavy harvest pumpkin.' },
    -- Hunting loot
    ['srp_venison'] = { label = 'Raw Venison', weight = 650, stack = true, client = { image = 'burger_chicken.png' }, description = 'Fresh venison — sell at the Paleto Butcher.' },
    ['srp_pelt'] = { label = 'Quality Pelt', weight = 550, stack = true, client = { image = 'dendrogyra_coral.png' }, description = 'Clean animal hide prized by traders.' },
    ['srp_prime_meat'] = { label = 'Prime Cut Meat', weight = 500, stack = true, client = { image = 'pizza_ham.png' }, description = 'Top-grade wild game cut.' },
    -- Construction shift loot (Wave 3)
    ['srp_concrete_bag'] = { label = 'Mixed Concrete Pack', weight = 600, stack = true, client = { image = 'paperbag.png' }, description = 'Bagged concrete mix — turn in at the Site Foreman desk.' },
    ['srp_rebar_bundle'] = { label = 'Rebar Bundle', weight = 700, stack = true, client = { image = 'metalscrap.png' }, description = 'Bundled reinforcement steel — turn in at the Site Foreman desk.' },
    ['srp_wiring_kit'] = { label = 'Electrical Wiring Kit', weight = 450, stack = true, client = { image = 'electronickit.png' }, description = 'Commercial conduit and wiring spool.' },
    ['srp_steel_beam'] = { label = 'Reinforced Steel Brace', weight = 950, stack = true, client = { image = 'steel.png' }, description = 'High-grade structural steel brace.' },
    -- Venues & music studio
    ['srp_espresso'] = {
        label = 'Bean Machine Espresso',
        weight = 200,
        stack = true,
        client = { image = 'coffee.png', status = { thirst = 280000 }, usetime = 2500 },
        description = 'Fresh double espresso shot.',
    },
    ['srp_gourmet_burger'] = {
        label = 'Heartstopper Burger',
        weight = 350,
        stack = true,
        client = { image = 'burger.png', status = { hunger = 420000 }, usetime = 3000 },
        description = 'Sizzling venue-crafted double burger.',
    },
    ['srp_cocktail'] = {
        label = 'Signature Cocktail',
        weight = 250,
        stack = true,
        client = { image = 'wine.png', status = { thirst = 300000 }, usetime = 2500 },
        description = 'Nightclub house cocktail.',
    },
    ['srp_demo_tape'] = {
        label = 'Studio Demo Tape',
        weight = 100,
        stack = true,
        client = { image = 'usb_device.png' },
        description = 'Freshly recorded music demo master.',
    },
    -- Underworld / boosting (Wave 3)
    ['srp_boost_dongle'] = {
        label = 'Encrypted Boost Dongle',
        weight = 150,
        stack = false,
        close = true,
        client = { image = 'usb_black.png' },
        description = 'Bypass chip linked to underground vehicle boosting contracts.',
    },
    ['srp_car_parts'] = {
        label = 'Stripped Auto Parts',
        weight = 850,
        stack = true,
        client = { image = 'veh_engine.png' },
        description = 'Salvaged high-demand components from underground contracts.',
    },
    -- Missing upstream Qbox P1 / ox.cfg compatibility items (verified missing from base items.lua)
    ['markedbills'] = {
        label = 'Marked Bills',
        weight = 100,
        stack = false,
        close = true,
        client = { image = 'markedbills.png' },
        description = 'Banded dye-marked currency from illicit jobs.',
    },
    ['moneybag'] = {
        label = 'Money Bag',
        weight = 500,
        stack = false,
        close = true,
        client = { image = 'moneybag.png' },
        description = 'Heavy cash bag.',
    },
    ['iphone'] = {
        label = 'iFruit Smartphone',
        weight = 250,
        stack = true,
        client = { image = 'iphone.png' },
        description = 'Second-hand smartphone accepted at pawn shops.',
    },
    ['samsungphone'] = {
        label = 'BitterSweet Smartphone',
        weight = 250,
        stack = true,
        client = { image = 'samsungphone.png' },
        description = 'Second-hand smartphone accepted at pawn shops.',
    },
    ['laptop'] = {
        label = 'Laptop Computer',
        weight = 1600,
        stack = true,
        client = { image = 'laptop.png' },
        description = 'Portable computer accepted at pawn shops.',
    },
    ['tablet'] = {
        label = 'Digital Tablet',
        weight = 900,
        stack = true,
        client = { image = 'tablet.png' },
        description = 'Slim touchscreen tablet accepted at pawn shops.',
    },
    ['cola'] = {
        label = 'eCola',
        weight = 350,
        stack = true,
        client = { image = 'cola.png', status = { thirst = 200000 }, usetime = 2500 },
        description = 'Deliciously infectious soda.',
    },
    -- END SRP CUSTOM ITEMS
}
