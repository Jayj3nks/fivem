-- Non-destructive, idempotent schema for srp_security audit logs (MariaDB >= 10.9.0 / 12.3 LTS).
-- Never drops existing tables.

CREATE TABLE IF NOT EXISTS `srp_security_audit` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    `severity` ENUM('info', 'warn', 'high', 'critical') NOT NULL DEFAULT 'info',
    `category` VARCHAR(48) NOT NULL,
    `rule` VARCHAR(64) NOT NULL,
    `source_id` INT NULL,
    `citizenid` VARCHAR(50) NULL,
    `license` VARCHAR(80) NULL,
    `resource` VARCHAR(64) NULL,
    `details` LONGTEXT NULL CHECK (`details` IS NULL OR JSON_VALID(`details`)),
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_sec_audit_created` ON `srp_security_audit` (`created_at`);
CREATE INDEX IF NOT EXISTS `idx_srp_sec_audit_citizen` ON `srp_security_audit` (`citizenid`, `created_at`);
CREATE INDEX IF NOT EXISTS `idx_srp_sec_audit_rule` ON `srp_security_audit` (`severity`, `rule`, `created_at`);
