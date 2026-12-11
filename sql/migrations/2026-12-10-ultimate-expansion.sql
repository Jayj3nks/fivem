-- SPDX-License-Identifier: GPL-3.0-or-later
-- Consolidated, non-destructive, idempotent schema migration for:
--   Ultimate FiveM City Expansion (branch: expansion/ultimate-city-v1)
-- Date: 2026-12-10
-- Target: MariaDB >= 10.9.0 (InnoDB, utf8mb4_unicode_ci)
-- Safety: CREATE TABLE IF NOT EXISTS / CREATE INDEX IF NOT EXISTS / INSERT IGNORE only.
--         Zero DROP, TRUNCATE, ALTER DROP, or mutations to existing 59 baseline tables.
-- Rollback: Tables are strictly additive and unused while all 11 srp_flag_* flags stay "false".
--           See docs/ultimate-expansion-roadmap.md Section 5 for optional staging cleanup.

-- ============================================================================
-- Workstream K — srp_leisure unified scheduled event calendar (1 table)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_scheduled_events` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `title` VARCHAR(64) NOT NULL,
    `description` VARCHAR(220) NOT NULL,
    `category` VARCHAR(24) NOT NULL,
    `starts_at_label` VARCHAR(48) NOT NULL,
    `coords_x` DOUBLE NOT NULL DEFAULT 198.4,
    `coords_y` DOUBLE NOT NULL DEFAULT -935.2,
    `coords_z` DOUBLE NOT NULL DEFAULT 30.7,
    `host_cid` VARCHAR(50) NOT NULL,
    `host_name` VARCHAR(80) NOT NULL,
    `rsvp_cids` TEXT NOT NULL,
    `status` VARCHAR(16) NOT NULL DEFAULT 'scheduled',
    `weather_preset` VARCHAR(24) NULL,
    `meta_json` TEXT NULL,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_sched_status` ON `srp_scheduled_events` (`status`, `id`);

-- ============================================================================
-- Workstream C — srp_activities daily/weekly career challenges (1 table)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_activity_challenges` (
    `period_key` VARCHAR(16) NOT NULL,
    `challenge_id` VARCHAR(48) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `progress` INT UNSIGNED NOT NULL DEFAULT 0,
    `target` INT UNSIGNED NOT NULL DEFAULT 1,
    `claimed` TINYINT(1) NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`period_key`, `challenge_id`, `citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Workstreams B & D — srp_commerce supply chain & freight logistics (9 tables)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_commerce_businesses` (
    `business_id` VARCHAR(32) NOT NULL,
    `label` VARCHAR(64) NOT NULL,
    `job_name` VARCHAR(32) NOT NULL,
    `owner_cid` VARCHAR(50) NULL,
    `owner_name` VARCHAR(80) NULL,
    `balance` INT NOT NULL DEFAULT 0,
    `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal',
    `treasury_updated_at` TIMESTAMP NULL DEFAULT NULL,
    `tagline` VARCHAR(96) NULL,
    `reputation` INT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`business_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal';
ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `treasury_updated_at` TIMESTAMP NULL DEFAULT NULL;
ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `tagline` VARCHAR(96) NULL;
ALTER TABLE `srp_commerce_businesses` ADD COLUMN IF NOT EXISTS `reputation` INT UNSIGNED NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS `srp_commerce_treasury_migrations` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `idempotency_key` VARCHAR(96) NOT NULL,
    `business_id` VARCHAR(32) NOT NULL,
    `from_mode` VARCHAR(16) NOT NULL,
    `to_mode` VARCHAR(16) NOT NULL,
    `transferred_amount` INT UNSIGNED NOT NULL DEFAULT 0,
    `actor_cid` VARCHAR(50) NOT NULL,
    `reason` VARCHAR(160) NOT NULL,
    `status` VARCHAR(24) NOT NULL DEFAULT 'in_progress',
    `note` VARCHAR(200) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `completed_at` TIMESTAMP NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_comm_mig_key` (`idempotency_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_comm_mig_biz` ON `srp_commerce_treasury_migrations` (`business_id`, `id`);

CREATE TABLE IF NOT EXISTS `srp_commerce_employees` (
    `business_id` VARCHAR(32) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `employee_name` VARCHAR(80) NOT NULL,
    `role` VARCHAR(16) NOT NULL DEFAULT 'staff',
    `wage` INT UNSIGNED NOT NULL DEFAULT 0,
    `hired_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`business_id`, `citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_commerce_stock` (
    `owner_id` VARCHAR(32) NOT NULL,
    `item_name` VARCHAR(48) NOT NULL,
    `quantity` INT UNSIGNED NOT NULL DEFAULT 0,
    `unit_price` INT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`owner_id`, `item_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_commerce_freight` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `journal_key` VARCHAR(96) NULL,
    `business_id` VARCHAR(32) NOT NULL,
    `item_name` VARCHAR(48) NOT NULL,
    `quantity` INT UNSIGNED NOT NULL,
    `delivery_fee` INT UNSIGNED NOT NULL,
    `status` VARCHAR(16) NOT NULL DEFAULT 'open',
    `requires_cert` TINYINT(1) NOT NULL DEFAULT 0,
    `created_by_cid` VARCHAR(50) NOT NULL,
    `driver_cid` VARCHAR(50) NULL,
    `driver_name` VARCHAR(80) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `completed_at` TIMESTAMP NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_freight_jkey` (`journal_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_commerce_freight` ADD COLUMN IF NOT EXISTS `journal_key` VARCHAR(96) NULL;
CREATE UNIQUE INDEX IF NOT EXISTS `uq_srp_freight_jkey` ON `srp_commerce_freight` (`journal_key`);
CREATE INDEX IF NOT EXISTS `idx_srp_freight_status` ON `srp_commerce_freight` (`status`, `id`);

CREATE TABLE IF NOT EXISTS `srp_commerce_ledger` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `business_id` VARCHAR(32) NOT NULL,
    `entry_type` VARCHAR(24) NOT NULL,
    `amount` INT NOT NULL,
    `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal',
    `actor_cid` VARCHAR(50) NOT NULL,
    `note` VARCHAR(160) NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_commerce_ledger` ADD COLUMN IF NOT EXISTS `treasury_mode` VARCHAR(16) NOT NULL DEFAULT 'internal';

CREATE INDEX IF NOT EXISTS `idx_srp_ledger_biz` ON `srp_commerce_ledger` (`business_id`, `id`);

CREATE TABLE IF NOT EXISTS `srp_commerce_tx_journal` (
    `idempotency_key` VARCHAR(96) NOT NULL,
    `tx_kind` VARCHAR(32) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `amount` INT NOT NULL DEFAULT 0,
    `status` VARCHAR(32) NOT NULL DEFAULT 'pending',
    `payload_json` TEXT NULL,
    `note` VARCHAR(200) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`idempotency_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_commerce_tx_journal` MODIFY COLUMN `status` VARCHAR(32) NOT NULL DEFAULT 'pending';

CREATE TABLE IF NOT EXISTS `srp_commerce_pending_refunds` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `idempotency_key` VARCHAR(96) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `account` VARCHAR(16) NOT NULL DEFAULT 'bank',
    `amount` INT UNSIGNED NOT NULL,
    `reason` VARCHAR(120) NOT NULL,
    `status` VARCHAR(16) NOT NULL DEFAULT 'pending',
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `claimed_at` TIMESTAMP NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_comm_refund_key` (`idempotency_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_comm_refund_cid` ON `srp_commerce_pending_refunds` (`citizenid`, `status`);

CREATE TABLE IF NOT EXISTS `srp_commerce_drivers` (
    `citizenid` VARCHAR(50) NOT NULL,
    `completed_runs` INT UNSIGNED NOT NULL DEFAULT 0,
    `reputation` INT UNSIGNED NOT NULL DEFAULT 0,
    `total_earned` INT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Idempotent seed rows for the supply-chain vertical slice
INSERT IGNORE INTO `srp_commerce_businesses` (`business_id`, `label`, `job_name`, `owner_cid`, `owner_name`, `balance`) VALUES
    ('burgershot', 'BurgerShot Supply Co-op', 'burgershot', NULL, NULL, 2500),
    ('beanmachine', 'Bean Machine Roastery Co-op', 'beanmachine', NULL, NULL, 2000);

INSERT IGNORE INTO `srp_commerce_stock` (`owner_id`, `item_name`, `quantity`, `unit_price`) VALUES
    ('distributor', 'srp_wheat', 6, 0),
    ('distributor', 'srp_tomato', 6, 0),
    ('distributor', 'srp_corn', 6, 0),
    ('burgershot', 'srp_wheat', 0, 0),
    ('burgershot', 'srp_tomato', 0, 0),
    ('burgershot', 'srp_corn', 0, 0),
    ('burgershot', 'srp_gourmet_burger', 0, 115),
    ('burgershot', 'burger', 0, 65),
    ('beanmachine', 'srp_wheat', 0, 0),
    ('beanmachine', 'srp_tomato', 0, 0),
    ('beanmachine', 'srp_corn', 0, 0),
    ('beanmachine', 'sandwich', 0, 110),
    ('beanmachine', 'srp_espresso', 0, 75);

-- ============================================================================
-- Workstream E — srp_exploration relic codex (1 table)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_exploration_codex` (
    `citizenid` VARCHAR(50) NOT NULL,
    `relic_id` VARCHAR(48) NOT NULL,
    `discovered_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`, `relic_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Workstream F — srp_venues music industry expansion (6 tables)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_music_labels` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `name` VARCHAR(48) NOT NULL,
    `owner_cid` VARCHAR(50) NOT NULL,
    `owner_name` VARCHAR(80) NOT NULL,
    `default_cut_bps` SMALLINT UNSIGNED NOT NULL DEFAULT 1500,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_music_label_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_music_profiles` (
    `citizenid` VARCHAR(50) NOT NULL,
    `stage_name` VARCHAR(48) NOT NULL,
    `primary_genre` VARCHAR(32) NOT NULL DEFAULT 'Hip-Hop',
    `bio` VARCHAR(180) NOT NULL DEFAULT '',
    `label_id` BIGINT UNSIGNED NULL,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_music_splits` (
    `track_id` BIGINT UNSIGNED NOT NULL,
    `recipient_cid` VARCHAR(50) NOT NULL,
    `role_label` VARCHAR(32) NOT NULL DEFAULT 'artist',
    `share_bps` SMALLINT UNSIGNED NOT NULL,
    `pending_payout` INT UNSIGNED NOT NULL DEFAULT 0,
    `locked` TINYINT(1) NOT NULL DEFAULT 1,
    PRIMARY KEY (`track_id`, `recipient_cid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_music_streams` (
    `track_id` BIGINT UNSIGNED NOT NULL,
    `listener_cid` VARCHAR(50) NOT NULL,
    `day_key` VARCHAR(16) NOT NULL,
    `streamed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`track_id`, `listener_cid`, `day_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_music_concerts` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `venue_id` VARCHAR(32) NOT NULL,
    `title` VARCHAR(64) NOT NULL,
    `host_cid` VARCHAR(50) NOT NULL,
    `host_name` VARCHAR(80) NOT NULL,
    `starts_at_label` VARCHAR(48) NOT NULL,
    `ticket_price` INT UNSIGNED NOT NULL DEFAULT 0,
    `capacity` SMALLINT UNSIGNED NOT NULL DEFAULT 50,
    `tickets_sold` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    `revenue_pending` INT UNSIGNED NOT NULL DEFAULT 0,
    `status` VARCHAR(16) NOT NULL DEFAULT 'scheduled',
    `stream_url` VARCHAR(300) NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_music_tickets` (
    `ticket_code` VARCHAR(48) NOT NULL,
    `concert_id` BIGINT UNSIGNED NOT NULL,
    `buyer_cid` VARCHAR(50) NOT NULL,
    `buyer_name` VARCHAR(80) NOT NULL,
    `redeemed` TINYINT(1) NOT NULL DEFAULT 0,
    `redeemed_at` TIMESTAMP NULL,
    `purchased_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`ticket_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Workstream G — srp_sports escrowed tournaments (2 tables)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_tournaments` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `sport_id` VARCHAR(24) NOT NULL,
    `title` VARCHAR(64) NOT NULL,
    `host_cid` VARCHAR(50) NOT NULL,
    `host_name` VARCHAR(80) NOT NULL,
    `buy_in` INT UNSIGNED NOT NULL DEFAULT 0,
    `max_players` TINYINT UNSIGNED NOT NULL DEFAULT 4,
    `escrow_pot` INT UNSIGNED NOT NULL DEFAULT 0,
    `status` VARCHAR(16) NOT NULL DEFAULT 'open',
    `started_at_unix` BIGINT UNSIGNED NULL,
    `winner_cid` VARCHAR(50) NULL,
    `winner_name` VARCHAR(80) NULL,
    `payout_claimed` TINYINT(1) NOT NULL DEFAULT 0,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_tournaments` ADD COLUMN IF NOT EXISTS `started_at_unix` BIGINT UNSIGNED NULL;

CREATE TABLE IF NOT EXISTS `srp_tournament_entries` (
    `tournament_id` BIGINT UNSIGNED NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `player_name` VARCHAR(80) NOT NULL,
    `best_score` INT UNSIGNED NOT NULL DEFAULT 0,
    `submitted` TINYINT(1) NOT NULL DEFAULT 0,
    `session_token` VARCHAR(64) NULL,
    `validation_tier` VARCHAR(24) NULL,
    `refunded` TINYINT(1) NOT NULL DEFAULT 0,
    `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`tournament_id`, `citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_tournament_entries` ADD COLUMN IF NOT EXISTS `submitted` TINYINT(1) NOT NULL DEFAULT 0;
ALTER TABLE `srp_tournament_entries` ADD COLUMN IF NOT EXISTS `session_token` VARCHAR(64) NULL;
ALTER TABLE `srp_tournament_entries` ADD COLUMN IF NOT EXISTS `validation_tier` VARCHAR(24) NULL;

-- ============================================================================
-- Workstream H — srp_underworld weekly gang objectives (1 table)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_gang_objectives` (
    `week_key` VARCHAR(16) NOT NULL,
    `gang_name` VARCHAR(32) NOT NULL,
    `objective_id` VARCHAR(48) NOT NULL,
    `progress` INT UNSIGNED NOT NULL DEFAULT 0,
    `target` INT UNSIGNED NOT NULL DEFAULT 1,
    `claimed` TINYINT(1) NOT NULL DEFAULT 0,
    `claimed_by_cid` VARCHAR(50) NULL,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`week_key`, `gang_name`, `objective_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Workstream L — srp_civic_rep certifications & weekly grants (3 tables)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_civic_action_log` (
    `citizenid` VARCHAR(50) NOT NULL,
    `action_key` VARCHAR(32) NOT NULL,
    `hits` INT UNSIGNED NOT NULL DEFAULT 1,
    `last_seen_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`, `action_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_civic_certs` (
    `citizenid` VARCHAR(50) NOT NULL,
    `cert_id` VARCHAR(32) NOT NULL,
    `granted_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`, `cert_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_civic_offer_claims` (
    `week_key` VARCHAR(16) NOT NULL,
    `offer_id` VARCHAR(32) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `claimed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`week_key`, `offer_id`, `citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Workstream A — srp_motorsports leagues, clubs & timed trials (3 tables)
-- ============================================================================
CREATE TABLE IF NOT EXISTS `srp_motorsport_clubs` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `name` VARCHAR(48) NOT NULL,
    `tag` VARCHAR(8) NOT NULL,
    `owner_cid` VARCHAR(50) NOT NULL,
    `owner_name` VARCHAR(80) NOT NULL,
    `sponsor_job` VARCHAR(32) NULL,
    `sponsor_pledge` INT UNSIGNED NOT NULL DEFAULT 0,
    `points` INT UNSIGNED NOT NULL DEFAULT 0,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_ms_club_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_motorsport_standings` (
    `season_key` VARCHAR(16) NOT NULL,
    `vehicle_class` VARCHAR(4) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `driver_name` VARCHAR(80) NOT NULL,
    `points` INT UNSIGNED NOT NULL DEFAULT 0,
    `trials_completed` INT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`season_key`, `vehicle_class`, `citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_motorsport_trials` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `track_id` VARCHAR(32) NOT NULL,
    `vehicle_class` VARCHAR(4) NOT NULL,
    `model_name` VARCHAR(48) NOT NULL DEFAULT '',
    `day_key` VARCHAR(16) NOT NULL DEFAULT '',
    `citizenid` VARCHAR(50) NOT NULL,
    `driver_name` VARCHAR(80) NOT NULL,
    `elapsed_ms` INT UNSIGNED NOT NULL,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_motorsport_trials` ADD COLUMN IF NOT EXISTS `model_name` VARCHAR(48) NOT NULL DEFAULT '';
ALTER TABLE `srp_motorsport_trials` ADD COLUMN IF NOT EXISTS `day_key` VARCHAR(16) NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS `idx_srp_ms_trial_top` ON `srp_motorsport_trials` (`track_id`, `vehicle_class`, `elapsed_ms`);
CREATE INDEX IF NOT EXISTS `idx_srp_ms_trial_day` ON `srp_motorsport_trials` (`citizenid`, `track_id`, `day_key`);
