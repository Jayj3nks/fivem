-- Non-destructive, idempotent schema for srp_telemetry (MariaDB >= 10.9.0 / 11.8+ LTS).

CREATE TABLE IF NOT EXISTS `srp_telemetry_economy` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `citizenid` VARCHAR(50) NULL,
    `direction` ENUM('faucet', 'sink') NOT NULL,
    `source_key` VARCHAR(64) NOT NULL,
    `amount` INT UNSIGNED NOT NULL,
    `is_coop` TINYINT(1) NOT NULL DEFAULT 0,
    `profile` VARCHAR(32) NOT NULL DEFAULT 'balanced_community',
    `online_count` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_tel_econ_created` ON `srp_telemetry_economy` (`created_at`, `source_key`);

CREATE TABLE IF NOT EXISTS `srp_telemetry_sessions` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `citizenid` VARCHAR(50) NOT NULL,
    `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `left_at` TIMESTAMP NULL DEFAULT NULL,
    `duration_sec` INT UNSIGNED NULL DEFAULT NULL,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_tel_sess_cid` ON `srp_telemetry_sessions` (`citizenid`, `joined_at`);
