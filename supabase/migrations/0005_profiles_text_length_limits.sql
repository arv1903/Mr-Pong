-- SCRUM-60: DB-side length limits matching services/api/schemas.py PROFILE_*_MAX_LENGTH.
-- NOT VALID enforces the limits on new writes without rescanning or rejecting existing rows.

ALTER TABLE profiles
    ADD CONSTRAINT profiles_bio_length_check CHECK (length(bio) <= 500) NOT VALID,
    ADD CONSTRAINT profiles_club_length_check CHECK (length(club) <= 100) NOT VALID,
    ADD CONSTRAINT profiles_username_length_check
        CHECK (username IS NULL OR length(username) <= 50) NOT VALID;
