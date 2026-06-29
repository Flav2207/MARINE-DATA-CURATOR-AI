-- 1. Database Initialization
CREATE DATABASE IF NOT EXISTS marine_curation DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE marine_curation;

-- 2. Clean Existing Structures to prevent conflicts
DROP TABLE IF EXISTS Occurrence;
DROP TABLE IF EXISTS Event;

-- 3. Core Event Entity Table
CREATE TABLE Event (
    eventID VARCHAR(255) NOT NULL,
    eventDate VARCHAR(100) DEFAULT NULL,
    PRIMARY KEY (eventID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. Dependent Occurrence Entity Table
CREATE TABLE Occurrence (
    occurrenceID VARCHAR(255) NOT NULL,
    eventID VARCHAR(255) DEFAULT NULL,
    scientificName VARCHAR(255) DEFAULT NULL,
    scientificNameID VARCHAR(255) DEFAULT NULL,
    kingdom VARCHAR(100) DEFAULT NULL,
    PRIMARY KEY (occurrenceID),
    KEY fk_event_idx (eventID),
    CONSTRAINT fk_event FOREIGN KEY (eventID) REFERENCES Event (eventID) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;