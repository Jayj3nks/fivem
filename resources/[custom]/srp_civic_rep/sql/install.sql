-- Non-destructive schema for srp_civic_rep (Civic Standing & daily-capped rebates).
CREATE TABLE IF NOT EXISTS `srp_civic_reputation` (
    `citizenid` VARCHAR(50) NOT NULL,
    `points` INT UNSIGNED NOT NULL DEFAULT 0,
    `positive_actions` INT UNSIGNED NOT NULL DEFAULT 0,
    `bonus_day_key` VARCHAR(10) NOT NULL DEFAULT '',
    `bonus_count_today` TINYINT UNSIGNED NOT NULL DEFAULT 0,
    `total_bonuses_earned` INT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
