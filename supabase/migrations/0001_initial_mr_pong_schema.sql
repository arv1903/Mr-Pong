-- Mr-Pong Initial Supabase Schema & RLS Policies
-- Enforces ITTF regulation table geometry (2740mm x 1525mm, net at 1370mm)

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    camera_preset TEXT NOT NULL CHECK (camera_preset IN ('side_diagonal', 'end_line')),
    fps INTEGER NOT NULL CHECK (fps >= 30 AND fps <= 240),
    video_storage_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'completed', 'failed')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS table_calibrations (
    session_id TEXT PRIMARY KEY REFERENCES sessions(id) ON DELETE CASCADE,
    camera_preset TEXT NOT NULL CHECK (camera_preset IN ('side_diagonal', 'end_line')),
    top_left_u REAL NOT NULL,
    top_left_v REAL NOT NULL,
    top_right_u REAL NOT NULL,
    top_right_v REAL NOT NULL,
    bottom_right_u REAL NOT NULL,
    bottom_right_v REAL NOT NULL,
    bottom_left_u REAL NOT NULL,
    bottom_left_v REAL NOT NULL,
    quad_area_px REAL NOT NULL CHECK (quad_area_px > 0)
);

CREATE TABLE IF NOT EXISTS ball_bounces (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    frame_index INTEGER NOT NULL CHECK (frame_index >= 0),
    timestamp_ms REAL NOT NULL CHECK (timestamp_ms >= 0),
    pixel_u REAL NOT NULL,
    pixel_v REAL NOT NULL,
    table_x_mm REAL NOT NULL CHECK (table_x_mm >= 0.0 AND table_x_mm <= 2740.0),
    table_y_mm REAL NOT NULL CHECK (table_y_mm >= 0.0 AND table_y_mm <= 1525.0),
    depth_zone TEXT NOT NULL CHECK (depth_zone IN ('short', 'middle', 'deep')),
    lateral_zone TEXT NOT NULL CHECK (lateral_zone IN ('forehand', 'center', 'backhand')),
    side TEXT NOT NULL CHECK (side IN ('near', 'far')),
    confidence REAL NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0)
);

CREATE TABLE IF NOT EXISTS player_strokes (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    start_frame INTEGER NOT NULL CHECK (start_frame >= 0),
    contact_frame INTEGER NOT NULL CHECK (contact_frame >= start_frame),
    end_frame INTEGER NOT NULL CHECK (end_frame >= contact_frame),
    stroke_type TEXT NOT NULL CHECK (
        stroke_type IN (
            'forehand_loop',
            'forehand_drive',
            'backhand_drive',
            'backhand_push',
            'serve'
        )
    ),
    elbow_angle_deg REAL NOT NULL CHECK (elbow_angle_deg > 0.0 AND elbow_angle_deg <= 180.0),
    knee_flexion_deg REAL NOT NULL CHECK (knee_flexion_deg > 0.0 AND knee_flexion_deg <= 180.0),
    shoulder_hip_separation_deg REAL NOT NULL CHECK (shoulder_hip_separation_deg >= 0.0 AND shoulder_hip_separation_deg <= 90.0),
    recovery_time_ms REAL NOT NULL CHECK (recovery_time_ms >= 0.0),
    wrist_speed_px_s REAL NOT NULL CHECK (wrist_speed_px_s >= 0.0)
);

CREATE TABLE IF NOT EXISTS coaching_reports (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    rule_id TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('critical', 'warning', 'positive')),
    category TEXT NOT NULL CHECK (category IN ('placement', 'stance', 'stroke_mechanics', 'recovery')),
    headline TEXT NOT NULL,
    metric_evidence TEXT NOT NULL,
    prescribed_drill TEXT NOT NULL
);

-- Indexes for session lookups
CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_ball_bounces_session_id ON ball_bounces(session_id);
CREATE INDEX IF NOT EXISTS idx_player_strokes_session_id ON player_strokes(session_id);
CREATE INDEX IF NOT EXISTS idx_coaching_reports_session_id ON coaching_reports(session_id);

-- @postgres-rls-begin
ALTER TABLE sessions ENABLE ROW LEVEL SECURITY;
CREATE POLICY sessions_owner_policy ON sessions
    FOR ALL
    USING (auth.uid()::text = user_id)
    WITH CHECK (auth.uid()::text = user_id);

ALTER TABLE table_calibrations ENABLE ROW LEVEL SECURITY;
CREATE POLICY table_calibrations_owner_policy ON table_calibrations
    FOR ALL
    USING (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text))
    WITH CHECK (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text));

ALTER TABLE ball_bounces ENABLE ROW LEVEL SECURITY;
CREATE POLICY ball_bounces_owner_policy ON ball_bounces
    FOR ALL
    USING (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text))
    WITH CHECK (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text));

ALTER TABLE player_strokes ENABLE ROW LEVEL SECURITY;
CREATE POLICY player_strokes_owner_policy ON player_strokes
    FOR ALL
    USING (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text))
    WITH CHECK (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text));

ALTER TABLE coaching_reports ENABLE ROW LEVEL SECURITY;
CREATE POLICY coaching_reports_owner_policy ON coaching_reports
    FOR ALL
    USING (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text))
    WITH CHECK (session_id IN (SELECT id FROM sessions WHERE user_id = auth.uid()::text));
