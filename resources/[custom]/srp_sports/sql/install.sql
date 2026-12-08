-- Non-destructive schema for srp_sports (Bowling, Pool, Golf, Basketball, Tennis leaderboards).
CREATE TABLE IF NOT EXISTS `srp_sports_stats` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `sport_id` VARCHAR(24) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `player_name` VARCHAR(80) NOT NULL,
    `score` INT UNSIGNED NOT NULL,
    `summary` VARCHAR(80) NULL DEFAULT NULL,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_sports_top` ON `srp_sports_stats` (`sport_id`, `score`);
