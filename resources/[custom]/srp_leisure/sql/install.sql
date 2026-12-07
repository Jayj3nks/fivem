-- Non-destructive, idempotent schema for srp_leisure arcade high-score leaderboards.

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
