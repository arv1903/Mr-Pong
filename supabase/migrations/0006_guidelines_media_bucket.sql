-- Mr-Pong Migration 0006: Public guidelines-media bucket (service-role writes only)

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES
    (
        'guidelines-media',
        'guidelines-media',
        true,
        20971520,
        ARRAY['image/jpeg', 'image/png', 'image/webp', 'video/mp4']
    )
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- No storage.objects policies: public buckets serve /object/public/* without RLS; anon/authenticated writes are denied by default RLS, service_role bypasses RLS for content uploads. Object layout: <guideline category>/<file>.
