-- Non-destructive schema for srp_venues (Music Studio catalog + offline pending royalties).
CREATE TABLE IF NOT EXISTS `srp_music_tracks` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `artist_cid` VARCHAR(50) NOT NULL,
    `artist_name` VARCHAR(80) NOT NULL,
    `label_name` VARCHAR(64) NULL DEFAULT NULL,
    `title` VARCHAR(64) NOT NULL,
    `genre` VARCHAR(32) NOT NULL DEFAULT 'Hip-Hop',
    `quality_score` TINYINT UNSIGNED NOT NULL DEFAULT 50,
    `streams` INT UNSIGNED NOT NULL DEFAULT 1,
    `royalties_earned` INT UNSIGNED NOT NULL DEFAULT 0,
    `pending_royalties` INT UNSIGNED NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE `srp_music_tracks`
    ADD COLUMN IF NOT EXISTS `pending_royalties` INT UNSIGNED NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS `idx_srp_music_charts` ON `srp_music_tracks` (`streams`, `royalties_earned`);
CREATE INDEX IF NOT EXISTS `idx_srp_music_artist` ON `srp_music_tracks` (`artist_cid`);
