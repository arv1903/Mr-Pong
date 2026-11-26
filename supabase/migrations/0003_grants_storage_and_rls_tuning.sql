-- Mr-Pong Migration 0003: API Grants, Storage Buckets & RLS InitPlan Tuning
-- Keeps 0001/0002 intact for SQLite DDL parity while preparing PostgreSQL for Data API & Storage.

-- 1. Explicit schema and table grants (deny anon on private tables; grant authenticated + service_role)
GRANT USAGE ON SCHEMA public TO anon, authenticated, service_role;

REVOKE ALL ON TABLE
    public.sessions,
    public.table_calibrations,
    public.ball_bounces,
    public.player_strokes,
    public.coaching_reports,
    public.profiles
FROM PUBLIC, anon;

GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
    public.sessions,
    public.table_calibrations,
    public.ball_bounces,
    public.player_strokes,
    public.coaching_reports,
    public.profiles
TO authenticated;

GRANT ALL ON TABLE
    public.sessions,
    public.table_calibrations,
    public.ball_bounces,
    public.player_strokes,
    public.coaching_reports,
    public.profiles
TO service_role;

-- 2. Tune RLS policies with (select auth.uid()) initPlan caching and explicit TO authenticated scope
DROP POLICY IF EXISTS sessions_owner_policy ON public.sessions;
CREATE POLICY sessions_owner_policy ON public.sessions
    FOR ALL
    TO authenticated
    USING ((select auth.uid())::text = user_id)
    WITH CHECK ((select auth.uid())::text = user_id);

DROP POLICY IF EXISTS table_calibrations_owner_policy ON public.table_calibrations;
CREATE POLICY table_calibrations_owner_policy ON public.table_calibrations
    FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    );

DROP POLICY IF EXISTS ball_bounces_owner_policy ON public.ball_bounces;
CREATE POLICY ball_bounces_owner_policy ON public.ball_bounces
    FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    );

DROP POLICY IF EXISTS player_strokes_owner_policy ON public.player_strokes;
CREATE POLICY player_strokes_owner_policy ON public.player_strokes
    FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    );

DROP POLICY IF EXISTS coaching_reports_owner_policy ON public.coaching_reports;
CREATE POLICY coaching_reports_owner_policy ON public.coaching_reports
    FOR ALL
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    )
    WITH CHECK (
        EXISTS (
            SELECT 1 FROM public.sessions s
            WHERE s.id = session_id AND s.user_id = (select auth.uid())::text
        )
    );

DROP POLICY IF EXISTS profiles_owner_select_policy ON public.profiles;
CREATE POLICY profiles_owner_select_policy ON public.profiles
    FOR SELECT
    TO authenticated
    USING ((select auth.uid())::text = id);

DROP POLICY IF EXISTS profiles_owner_insert_policy ON public.profiles;
CREATE POLICY profiles_owner_insert_policy ON public.profiles
    FOR INSERT
    TO authenticated
    WITH CHECK ((select auth.uid())::text = id);

DROP POLICY IF EXISTS profiles_owner_update_policy ON public.profiles;
CREATE POLICY profiles_owner_update_policy ON public.profiles
    FOR UPDATE
    TO authenticated
    USING ((select auth.uid())::text = id)
    WITH CHECK ((select auth.uid())::text = id);

DROP POLICY IF EXISTS profiles_owner_delete_policy ON public.profiles;
CREATE POLICY profiles_owner_delete_policy ON public.profiles
    FOR DELETE
    TO authenticated
    USING ((select auth.uid())::text = id);

-- 3. Storage buckets: private rally-videos (50 MiB) and public avatars (5 MiB)
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    (
        'rally-videos',
        'rally-videos',
        false,
        52428800,
        ARRAY['video/mp4', 'video/quicktime']
    ),
    (
        'avatars',
        'avatars',
        true,
        5242880,
        ARRAY['image/jpeg', 'image/png', 'image/webp']
    )
ON CONFLICT (id) DO UPDATE
SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- 4. Storage RLS policies (path layout: <user_id>/<filename>)
DROP POLICY IF EXISTS rally_videos_owner_select ON storage.objects;
CREATE POLICY rally_videos_owner_select ON storage.objects
    FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'rally-videos'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS rally_videos_owner_insert ON storage.objects;
CREATE POLICY rally_videos_owner_insert ON storage.objects
    FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'rally-videos'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS rally_videos_owner_update ON storage.objects;
CREATE POLICY rally_videos_owner_update ON storage.objects
    FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'rally-videos'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    )
    WITH CHECK (
        bucket_id = 'rally-videos'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS rally_videos_owner_delete ON storage.objects;
CREATE POLICY rally_videos_owner_delete ON storage.objects
    FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'rally-videos'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS avatars_owner_select ON storage.objects;
CREATE POLICY avatars_owner_select ON storage.objects
    FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS avatars_owner_insert ON storage.objects;
CREATE POLICY avatars_owner_insert ON storage.objects
    FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS avatars_owner_update ON storage.objects;
CREATE POLICY avatars_owner_update ON storage.objects
    FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    )
    WITH CHECK (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );

DROP POLICY IF EXISTS avatars_owner_delete ON storage.objects;
CREATE POLICY avatars_owner_delete ON storage.objects
    FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = (select auth.uid())::text
    );
