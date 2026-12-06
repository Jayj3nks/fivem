-- Non-destructive, idempotent schema for srp_onboarding (MariaDB >= 10.9.0 / 12.3 LTS).
-- Never drops existing tables. Double-claim prevented via reward_claimed atomic update.

CREATE TABLE IF NOT EXISTS `srp_onboarding_progress` (
    `citizenid` VARCHAR(50) NOT NULL,
    `completed_steps` LONGTEXT NOT NULL DEFAULT '{}' CHECK (JSON_VALID(`completed_steps`)),
    `skipped` TINYINT(1) NOT NULL DEFAULT 0,
    `reward_claimed` TINYINT(1) NOT NULL DEFAULT 0,
    `reward_amount` INT UNSIGNED NOT NULL DEFAULT 0,
    `started_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `completed_at` TIMESTAMP NULL DEFAULT NULL,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_onboarding_completed` ON `srp_onboarding_progress` (`completed_at`);
