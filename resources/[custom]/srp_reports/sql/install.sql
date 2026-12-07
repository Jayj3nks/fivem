-- Non-destructive, idempotent schema for srp_reports (MariaDB >= 10.9.0 / 11.8+ LTS).
-- Every report claim/close stores the staff identifier & resolution note for accountability.

CREATE TABLE IF NOT EXISTS `srp_player_reports` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `status` ENUM('open', 'claimed', 'closed') NOT NULL DEFAULT 'open',
    `category` VARCHAR(32) NOT NULL DEFAULT 'general',
    `reporter_source` INT NOT NULL,
    `reporter_cid` VARCHAR(50) NULL,
    `reporter_name` VARCHAR(80) NOT NULL,
    `reporter_license` VARCHAR(80) NULL,
    `message` VARCHAR(400) NOT NULL,
    `claimed_by_cid` VARCHAR(50) NULL,
    `claimed_by_name` VARCHAR(80) NULL,
    `resolution_note` VARCHAR(300) NULL,
    `closed_at` TIMESTAMP NULL DEFAULT NULL,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_reports_status` ON `srp_player_reports` (`status`, `created_at`);
CREATE INDEX IF NOT EXISTS `idx_srp_reports_reporter` ON `srp_player_reports` (`reporter_cid`, `created_at`);
