-- SPDX-License-Identifier: GPL-3.0-or-later
-- Additive, idempotent migration for Unified Economy, Multi-Industry Business Growth,
-- and Multi-Discipline Crafting + Owned Property Workbenches (`srp_crafting` + `srp_commerce`).
-- Date: 2026-12-18
-- Target: MariaDB >= 10.9.0 (InnoDB, utf8mb4_unicode_ci)
-- Safety: Strictly CREATE TABLE IF NOT EXISTS / ALTER TABLE ... ADD COLUMN IF NOT EXISTS / INSERT IGNORE.
--         Zero DROP, TRUNCATE, or destructive modifications to existing tables.

-- ============================================================================
-- 1. srp_commerce — Business Growth Tiers & Daily Walk-In Counter Shift Tracking
-- ============================================================================
ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `tier` TINYINT UNSIGNED NOT NULL DEFAULT 1;
ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `shift_sales_today` INT UNSIGNED NOT NULL DEFAULT 0;
ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `shift_day_key` VARCHAR(16) NULL DEFAULT NULL;

-- Seed all 8 diverse player-ownable industry co-ops (preserves existing owners/balances via INSERT IGNORE)
INSERT IGNORE INTO `srp_commerce_businesses` (`business_id`, `label`, `job_name`, `owner_cid`, `owner_name`, `balance`, `treasury_mode`, `tagline`, `reputation`, `tier`) VALUES
    ('burgershot',       'BurgerShot Supply Co-op',            'burgershot',       NULL, NULL, 2500, 'internal', 'Farm-to-grill burgers & smoked venison sourced locally.', 0, 1),
    ('beanmachine',      'Bean Machine Roastery Co-op',        'beanmachine',      NULL, NULL, 2000, 'internal', 'Locally roasted espresso, sandwiches & Grapeseed harvest pies.', 0, 1),
    ('upnatom',          'Vinewood Up-n-Atom Bottling Co-op',  'upnatom',          NULL, NULL, 2000, 'internal', 'Small-batch craft sodas & chilled beverages.', 0, 1),
    ('vinewoodtap',      'West Vinewood Tap & Smokehouse',     'vinewoodtap',      NULL, NULL, 3000, 'internal', 'House-brewed ales, coastal seafood platters & single-origin coffee.', 0, 1),
    ('cypress_foundry',  'Cypress Foundry & Hardware Co-op',   'cypress_foundry',  NULL, NULL, 3500, 'internal', 'Forged gathering tools, tradesman kits & business expansion crates.', 0, 1),
    ('ls_auto_depot',    'LS Auto Parts & Performance Depot',  'ls_auto_depot',    NULL, NULL, 4000, 'internal', 'Crafted vehicle repair kits, harnesses & motorsport tuning gear.', 0, 1),
    ('vespucci_jewelers','Vespucci Jewelry & Luxury Exchange', 'vespucci_jewelers',NULL, NULL, 4500, 'internal', 'Refined bullion bars, hand-set diamond rings & luxury timepieces.', 0, 1),
    ('pillbox_wellness', 'Pillbox Wellness & Outfitter Co-op', 'pillbox_wellness', NULL, NULL, 2800, 'internal', 'Field trauma kits, reinforced leather packs & protective gear.', 0, 1);

-- Seed regional distributor initial commodity pool across ALL gathering & salvage disciplines
INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES
    ('distributor', 'srp_wheat',         6, 0),
    ('distributor', 'srp_tomato',        6, 0),
    ('distributor', 'srp_corn',          6, 0),
    ('distributor', 'srp_pumpkin',       4, 0),
    ('distributor', 'srp_bass',          6, 0),
    ('distributor', 'srp_salmon',        4, 0),
    ('distributor', 'srp_venison',       6, 0),
    ('distributor', 'srp_pelt',          4, 0),
    ('distributor', 'srp_prime_meat',    4, 0),
    ('distributor', 'srp_iron_ore',      6, 0),
    ('distributor', 'srp_copper_ore',    6, 0),
    ('distributor', 'srp_silver_ore',    4, 0),
    ('distributor', 'srp_uncut_diamond', 2, 0),
    ('distributor', 'srp_concrete_bag',  6, 0),
    ('distributor', 'srp_rebar_bundle',  6, 0),
    ('distributor', 'srp_wiring_kit',    4, 0),
    ('distributor', 'srp_steel_beam',    4, 0),
    ('distributor', 'srp_car_parts',     4, 0),
    ('distributor', 'steel',             6, 0),
    ('distributor', 'aluminum',          4, 0),
    ('distributor', 'copper',            6, 0),
    ('distributor', 'goldchain',         4, 0);

-- ============================================================================
-- 2. srp_crafting — Owned Property Home Workbenches & Crafting Mastery Stats
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_crafting_benches` (
    `property_id` INT NOT NULL,
    `owner_cid` VARCHAR(50) NOT NULL,
    `property_name` VARCHAR(128) NOT NULL DEFAULT 'Owned Property',
    `coords_x` DOUBLE NOT NULL DEFAULT 0,
    `coords_y` DOUBLE NOT NULL DEFAULT 0,
    `coords_z` DOUBLE NOT NULL DEFAULT 0,
    `bench_tier` TINYINT UNSIGNED NOT NULL DEFAULT 1,
    `installed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`property_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_craft_bench_owner` ON `srp_crafting_benches` (`owner_cid`);

CREATE TABLE IF NOT EXISTS `srp_crafting_stats` (
    `citizenid` VARCHAR(50) NOT NULL,
    `discipline` VARCHAR(32) NOT NULL,
    `crafts_completed` INT UNSIGNED NOT NULL DEFAULT 0,
    `bonus_yields` INT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`, `discipline`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
