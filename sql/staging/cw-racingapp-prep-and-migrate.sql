-- SPDX-License-Identifier: GPL-3.0-or-later
-- STAGING-ONLY preparation & non-destructive migration for Coffeelot/cw-racingapp v6.2.11 (b3cc5dd4).
-- DO NOT run on production until G1 staging evaluation passes and a backup is taken.
-- Fixes upstream utf8_general_ci / utf8mb4_general_ci collations to utf8mb4_unicode_ci.
-- Preserves existing `lapraces` table completely untouched (zero DROP TABLE statements).

CREATE TABLE IF NOT EXISTS `race_tracks` (
    `id` INT(11) NOT NULL AUTO_INCREMENT,
    `name` VARCHAR(50) NULL DEFAULT NULL,
    `checkpoints` TEXT NULL DEFAULT NULL,
    `metadata` TEXT NULL DEFAULT NULL,
    `creatorid` VARCHAR(50) NULL DEFAULT NULL,
    `creatorname` VARCHAR(50) NULL DEFAULT NULL,
    `racerid` VARCHAR(50) NOT NULL DEFAULT '',
    `distance` INT(11) NULL DEFAULT NULL,
    `raceid` VARCHAR(50) NULL DEFAULT NULL,
    `access` TEXT NULL DEFAULT NULL,
    `curated` TINYINT(4) NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_race_tracks_raceid` (`raceid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `racer_names` (
    `id` INT(11) NOT NULL AUTO_INCREMENT,
    `racerid` VARCHAR(50) NOT NULL,
    `citizenid` VARCHAR(50) NOT NULL,
    `racername` VARCHAR(64) NOT NULL,
    `lasttouched` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `races` INT(11) NOT NULL DEFAULT 0,
    `wins` INT(11) NOT NULL DEFAULT 0,
    `tracks` INT(11) NOT NULL DEFAULT 0,
    `auth` VARCHAR(50) NULL DEFAULT 'racer',
    `crew` VARCHAR(50) NULL DEFAULT NULL,
    `createdby` VARCHAR(50) NULL DEFAULT NULL,
    `revoked` TINYINT(4) NULL DEFAULT 0,
    `ranking` INT(11) NOT NULL DEFAULT 0,
    `active` INT(11) NOT NULL DEFAULT 0,
    `crypto` INT(11) NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    INDEX `idx_racer_names_racerid` (`racerid`),
    INDEX `idx_racer_names_cid` (`citizenid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `racing_races` (
    `id` INT(11) NOT NULL AUTO_INCREMENT,
    `raceId` VARCHAR(255) NOT NULL,
    `trackId` VARCHAR(255) NOT NULL,
    `results` JSON NULL,
    `amountOfRacers` INT(11) NOT NULL,
    `laps` INT(11) NOT NULL,
    `hostName` VARCHAR(255) NULL,
    `maxClass` VARCHAR(50) NULL,
    `ghosting` BOOLEAN NOT NULL DEFAULT FALSE,
    `ranked` BOOLEAN NOT NULL DEFAULT FALSE,
    `reversed` BOOLEAN NOT NULL DEFAULT FALSE,
    `firstPerson` BOOLEAN NOT NULL DEFAULT FALSE,
    `automated` BOOLEAN NOT NULL DEFAULT FALSE,
    `drift` BOOLEAN NOT NULL DEFAULT FALSE,
    `hidden` BOOLEAN NOT NULL DEFAULT FALSE,
    `silent` BOOLEAN NOT NULL DEFAULT FALSE,
    `buyIn` INT(11) NOT NULL DEFAULT 0,
    `data` JSON NULL,
    `timestamp` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    INDEX `idx_raceId` (`raceId`),
    INDEX `idx_trackId` (`trackId`),
    INDEX `idx_timestamp` (`timestamp`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `track_times` (
    `id` INT(11) NOT NULL AUTO_INCREMENT,
    `trackId` VARCHAR(255) NOT NULL,
    `racerName` VARCHAR(255) NOT NULL,
    `racerid` VARCHAR(50) NOT NULL,
    `carClass` VARCHAR(50) NOT NULL,
    `vehicleModel` VARCHAR(255) NOT NULL,
    `raceType` VARCHAR(50) NOT NULL,
    `time` INT(11) NOT NULL,
    `reversed` BOOLEAN NOT NULL DEFAULT FALSE,
    `pbHistory` JSON NULL,
    `timestamp` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    INDEX `idx_trackId` (`trackId`),
    INDEX `idx_racerName` (`racerName`),
    INDEX `idx_track_racer_class` (`trackId`, `racerName`, `carClass`, `raceType`, `reversed`),
    INDEX `idx_time` (`time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `racing_crews` (
    `id` INT(11) NOT NULL AUTO_INCREMENT,
    `crew_name` VARCHAR(64) NULL DEFAULT NULL,
    `members` JSON NULL DEFAULT NULL,
    `wins` INT(11) NULL DEFAULT 0,
    `races` INT(11) NULL DEFAULT 0,
    `rank` INT(11) NULL DEFAULT 0,
    `founder_name` VARCHAR(80) NULL DEFAULT NULL,
    `founder_citizenid` VARCHAR(50) NULL DEFAULT NULL,
    `founder_racerid` VARCHAR(50) NULL DEFAULT NULL,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Idempotently copy any existing qbx_lapraces tracks without deleting source `lapraces` rows.
INSERT IGNORE INTO `race_tracks` (`name`, `checkpoints`, `metadata`, `creatorid`, `creatorname`, `racerid`, `distance`, `raceid`, `access`, `curated`)
SELECT
    l.`name`,
    l.`checkpoints`,
    '{}',
    l.`creator`,
    l.`creator`,
    COALESCE(l.`creator`, ''),
    l.`distance`,
    l.`raceid`,
    '{}',
    0
FROM `lapraces` l
WHERE l.`raceid` IS NOT NULL AND l.`raceid` <> '';
