-- Mr-Pong Local Development Seed (Tenant A & Tenant B)
-- Executed automatically on `bunx supabase db reset` after numbered migrations.

INSERT INTO auth.users (
    id,
    instance_id,
    aud,
    role,
    email,
    email_confirmed_at,
    confirmation_token,
    recovery_token,
    email_change_token_new,
    email_change,
    raw_app_meta_data,
    raw_user_meta_data,
    created_at,
    updated_at
)
VALUES
    (
        '00000000-0000-0000-0000-0000000000a1'::uuid,
        '00000000-0000-0000-0000-000000000000'::uuid,
        'authenticated',
        'authenticated',
        'tenant-a@mr-pong.local',
        CURRENT_TIMESTAMP,
        '',
        '',
        '',
        '',
        '{"provider":"email","providers":["email"]}'::jsonb,
        '{"display_name":"Player Tenant A","dominant_hand":"right"}'::jsonb,
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    ),
    (
        '00000000-0000-0000-0000-0000000000b2'::uuid,
        '00000000-0000-0000-0000-000000000000'::uuid,
        'authenticated',
        'authenticated',
        'tenant-b@mr-pong.local',
        CURRENT_TIMESTAMP,
        '',
        '',
        '',
        '',
        '{"provider":"email","providers":["email"]}'::jsonb,
        '{"display_name":"Player Tenant B","dominant_hand":"left"}'::jsonb,
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    )
ON CONFLICT (id) DO NOTHING;

INSERT INTO auth.identities (
    id,
    user_id,
    provider_id,
    identity_data,
    provider,
    last_sign_in_at,
    created_at,
    updated_at
)
VALUES
    (
        '00000000-0000-0000-0000-0000000000a1'::uuid,
        '00000000-0000-0000-0000-0000000000a1'::uuid,
        '00000000-0000-0000-0000-0000000000a1',
        '{"sub":"00000000-0000-0000-0000-0000000000a1","email":"tenant-a@mr-pong.local"}'::jsonb,
        'email',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    ),
    (
        '00000000-0000-0000-0000-0000000000b2'::uuid,
        '00000000-0000-0000-0000-0000000000b2'::uuid,
        '00000000-0000-0000-0000-0000000000b2',
        '{"sub":"00000000-0000-0000-0000-0000000000b2","email":"tenant-b@mr-pong.local"}'::jsonb,
        'email',
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP,
        CURRENT_TIMESTAMP
    )
ON CONFLICT (provider_id, provider) DO NOTHING;

INSERT INTO public.profiles (
    id,
    email,
    display_name,
    username,
    club,
    dominant_hand,
    grip_type,
    playing_style,
    preferred_camera_preset
)
VALUES
    (
        '00000000-0000-0000-0000-0000000000a1',
        'tenant-a@mr-pong.local',
        'Player Tenant A',
        'tenant_a',
        'ITTF Club Jakarta',
        'right',
        'shakehand',
        'offensive',
        'side_diagonal'
    ),
    (
        '00000000-0000-0000-0000-0000000000b2',
        'tenant-b@mr-pong.local',
        'Player Tenant B',
        'tenant_b',
        'ITTF Club Bandung',
        'left',
        'penhold',
        'all_round',
        'end_line'
    )
ON CONFLICT (id) DO UPDATE
SET
    display_name = EXCLUDED.display_name,
    username = EXCLUDED.username,
    club = EXCLUDED.club,
    dominant_hand = EXCLUDED.dominant_hand,
    grip_type = EXCLUDED.grip_type,
    playing_style = EXCLUDED.playing_style,
    preferred_camera_preset = EXCLUDED.preferred_camera_preset;

INSERT INTO public.sessions (
    id,
    user_id,
    camera_preset,
    fps,
    status,
    source_type,
    title
)
VALUES
    (
        'seed-session-tenant-a',
        '00000000-0000-0000-0000-0000000000a1',
        'side_diagonal',
        60,
        'completed',
        'live',
        'Tenant A Forehand Loop Drill'
    ),
    (
        'seed-session-tenant-b',
        '00000000-0000-0000-0000-0000000000b2',
        'end_line',
        60,
        'completed',
        'upload',
        'Tenant B Match Review'
    )
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.table_calibrations (
    session_id,
    camera_preset,
    top_left_u,
    top_left_v,
    top_right_u,
    top_right_v,
    bottom_right_u,
    bottom_right_v,
    bottom_left_u,
    bottom_left_v,
    quad_area_px
)
VALUES
    (
        'seed-session-tenant-a',
        'side_diagonal',
        220.0,
        310.0,
        1060.0,
        290.0,
        1180.0,
        650.0,
        120.0,
        670.0,
        342000.0
    ),
    (
        'seed-session-tenant-b',
        'end_line',
        300.0,
        200.0,
        980.0,
        200.0,
        1120.0,
        720.0,
        160.0,
        720.0,
        426400.0
    )
ON CONFLICT (session_id) DO NOTHING;
