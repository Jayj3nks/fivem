-- Non-destructive schema for srp_underworld (gang territory / turf ownership & cooldowns).
CREATE TABLE IF NOT EXISTS `srp_turf_zones` (
    `zone_id` VARCHAR(32) NOT NULL,
    `label` VARCHAR(64) NOT NULL,
    `owner_gang` VARCHAR(32) NOT NULL DEFAULT 'none',
    `owner_label` VARCHAR(64) NOT NULL DEFAULT 'Unclaimed',
    `captures_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `cooldown_until_unix` BIGINT UNSIGNED NOT NULL DEFAULT 0,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`zone_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
