-- Non-destructive schema for srp_leisure (arcade leaderboards + seasonal scavenger claims).
CREATE TABLE IF NOT EXISTS `srp_arcade_scores` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `game_id` VARCHAR(24) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `player_name` VARCHAR(80) NOT NULL,
    `score` INT UNSIGNED NOT NULL,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_arcade_top` ON `srp_arcade_scores` (`game_id`, `score`);

CREATE TABLE IF NOT EXISTS `srp_seasonal_claims` (
    `season_key` VARCHAR(24) NOT NULL,
    `spot_id` VARCHAR(32) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `claimed_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`season_key`, `spot_id`, `citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
