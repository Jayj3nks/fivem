-- Non-destructive, idempotent schema for srp_skills (MariaDB >= 10.9.0 / 11.8+ LTS).

CREATE TABLE IF NOT EXISTS `srp_player_skills` (
    `citizenid` VARCHAR(50) NOT NULL,
    `skill` VARCHAR(32) NOT NULL,
    `xp` INT UNSIGNED NOT NULL DEFAULT 0,
    `level` TINYINT UNSIGNED NOT NULL DEFAULT 1,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`, `skill`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
