-- Non-destructive schema for srp_families (households, relationships, noticeboard).
CREATE TABLE IF NOT EXISTS `srp_families` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `name` VARCHAR(48) NOT NULL,
    `motto` VARCHAR(120) NULL DEFAULT NULL,
    `notice` VARCHAR(260) NULL DEFAULT NULL,
    `owner_cid` VARCHAR(50) NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_srp_family_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `srp_family_members` (
    `citizenid` VARCHAR(50) NOT NULL,
    `family_id` BIGINT UNSIGNED NOT NULL,
    `member_name` VARCHAR(80) NOT NULL,
    `relation_tag` VARCHAR(24) NOT NULL DEFAULT 'Member',
    `is_owner` TINYINT(1) NOT NULL DEFAULT 0,
    `joined_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`citizenid`),
    KEY `idx_srp_fam_members_fid` (`family_id`),
    CONSTRAINT `fk_srp_fam_members_family` FOREIGN KEY (`family_id`) REFERENCES `srp_families` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
