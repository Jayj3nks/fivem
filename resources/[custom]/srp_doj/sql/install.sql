-- Non-destructive schema for srp_doj (DOJ court dockets & legal filings).
CREATE TABLE IF NOT EXISTS `srp_court_dockets` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `case_number` VARCHAR(24) NOT NULL,
    `case_type` VARCHAR(24) NOT NULL DEFAULT 'criminal',
    `status` ENUM('filed', 'scheduled', 'resolved', 'dismissed') NOT NULL DEFAULT 'filed',
    `title` VARCHAR(80) NOT NULL,
    `filer_cid` VARCHAR(50) NOT NULL,
    `filer_name` VARCHAR(80) NOT NULL,
    `filer_role` VARCHAR(24) NOT NULL,
    `defendant_name` VARCHAR(80) NOT NULL,
    `defendant_cid` VARCHAR(50) NULL DEFAULT NULL,
    `hearing_at` VARCHAR(64) NULL DEFAULT NULL,
    `summary` VARCHAR(400) NOT NULL,
    `judge_name` VARCHAR(80) NULL DEFAULT NULL,
    `verdict` VARCHAR(300) NULL DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_docket_case` (`case_number`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE INDEX IF NOT EXISTS `idx_srp_docket_status` ON `srp_court_dockets` (`status`, `created_at`);
