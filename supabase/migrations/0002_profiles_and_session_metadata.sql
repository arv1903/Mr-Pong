-- Mr-Pong Migration 0002: Player Profiles, Session Source Metadata & Auth Register Trigger
-- Do not modify 0001_initial_mr_pong_schema.sql; extends schema for FE/BE Sprint 1-2.

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    username TEXT UNIQUE,
    bio TEXT NOT NULL DEFAULT '',
    club TEXT NOT NULL DEFAULT '',
    height_cm REAL CHECK (height_cm IS NULL OR (height_cm >= 100.0 AND height_cm <= 250.0)),
    dominant_hand TEXT NOT NULL DEFAULT 'right' CHECK (dominant_hand IN ('right', 'left')),
    grip_type TEXT NOT NULL DEFAULT 'shakehand' CHECK (grip_type IN ('shakehand', 'penhold')),
    playing_style TEXT NOT NULL DEFAULT 'all_round' CHECK (playing_style IN ('offensive', 'all_round', 'defensive')),
    preferred_camera_preset TEXT NOT NULL DEFAULT 'side_diagonal' CHECK (preferred_camera_preset IN ('side_diagonal', 'end_line')),
    avatar_url TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE sessions ADD COLUMN source_type TEXT NOT NULL DEFAULT 'live' CHECK (source_type IN ('live', 'upload'));
ALTER TABLE sessions ADD COLUMN title TEXT NOT NULL DEFAULT '';

CREATE INDEX IF NOT EXISTS idx_sessions_user_source ON sessions(user_id, source_type);

-- @postgres-rls-begin
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;

CREATE POLICY profiles_owner_select_policy ON profiles
    FOR SELECT
    USING (auth.uid()::text = id);

CREATE POLICY profiles_owner_insert_policy ON profiles
    FOR INSERT
    WITH CHECK (auth.uid()::text = id);

CREATE POLICY profiles_owner_update_policy ON profiles
    FOR UPDATE
    USING (auth.uid()::text = id)
    WITH CHECK (auth.uid()::text = id);

CREATE POLICY profiles_owner_delete_policy ON profiles
    FOR DELETE
    USING (auth.uid()::text = id);

CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
BEGIN
    INSERT INTO public.profiles (
        id,
        email,
        display_name,
        dominant_hand
    )
    VALUES (
        NEW.id::text,
        COALESCE(NEW.email, NEW.id::text || '@mr-pong.local'),
        COALESCE(
            NULLIF(trim(NEW.raw_user_meta_data->>'display_name'), ''),
            split_part(COALESCE(NEW.email, 'player'), '@', 1)
        ),
        CASE
            WHEN NEW.raw_user_meta_data->>'dominant_hand' IN ('right', 'left')
            THEN NEW.raw_user_meta_data->>'dominant_hand'
            ELSE 'right'
        END
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
    AFTER INSERT ON auth.users
    FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();
