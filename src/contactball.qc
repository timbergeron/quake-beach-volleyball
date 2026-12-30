// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
// Gameplay resolves one impulse. Draw that contact on the two different
// rigs while the client blends into the stroke. Neither shell can collide.
.entity nodrawtoclient, viewmodelforclient;
entity bv_display_actor, bv_display_world, bv_display_view;
float bv_display_model, bv_set_cap, bv_display_lane;
vector bv_display_entry;
float bv_display_kind, bv_display_frame;
// A hit that lands before the arm does whips through the rest of the swing.
const float BV_SWING_CATCH_UP = 0.045;

// Contact centers fitted against both exported meshes. Forearms meet the
// underside behind the joined wrists. Attacks meet the open striking palm.
vector(float frame, float view) BV_ReboundPoint =
{
    // Resting ball centers measured on the two skinned rigs.
    if (view)
    {
        if (frame == BV_ANIM_DOUBLE_KNEE) return '12.68 0.17 -2.49';
        if (frame == BV_ANIM_CHALLENGE) return '18.6 0.69 4.84';
        if (frame == BV_ANIM_FLY_L) return '17.34 4.24 6.59';
        if (frame == BV_ANIM_FLY_R) return '17.34 -4.24 6.59';
        if (frame == BV_ANIM_CHEST_BUMP) return '12.67 0.17 0.51';
        if (frame == BV_ANIM_TWIST_L) return '11.93 5.6 2.57';
        if (frame == BV_ANIM_TWIST_R) return '11.97 -5.2 2.57';
        if (frame == BV_ANIM_JOUST) return '18.8 0 4.36';
    }
    if (frame == BV_ANIM_DOUBLE_KNEE) return '20.27 -0.25 13.10';
    if (frame == BV_ANIM_CHALLENGE) return '21.8 0 47.79';
    if (frame == BV_ANIM_FLY_L) return '30.08 8.28 12.98';
    if (frame == BV_ANIM_FLY_R) return '30.08 -8.28 12.98';
    if (frame == BV_ANIM_CHEST_BUMP) return '18.21 -0.39 27';
    if (frame == BV_ANIM_TWIST_L) return '14.06 5.24 25.65';
    if (frame == BV_ANIM_TWIST_R) return '13.73 -5.82 25.52';
    if (frame == BV_ANIM_JOUST) return '21.8 0 47.79';
    if (frame == BV_ANIM_REDIRECT + 2)
    {
        if (view) return '14 0 9';
        return '9.5 0 57.2';
    }
    if (frame == BV_ANIM_SEAM_L || frame == BV_ANIM_SEAM_R) frame = BV_ANIM_PASS_LOW;
    if (frame == BV_ANIM_HOP_SERVE + BV_ANIM_HOP_SERVE_COUNT - 1) frame = BV_ANIM_FLOAT_SERVE;
    if (frame == BV_ANIM_CHASE_BUMP) frame = BV_ANIM_BUMP_SET;
    if (frame == BV_ANIM_DIG || frame == BV_ANIM_KNEE_SAVE) frame = BV_ANIM_PASS_LOW;
    if (frame == BV_ANIM_RUNOUT_L) frame = BV_ANIM_PASS_L;
    if (frame == BV_ANIM_RUNOUT_R) frame = BV_ANIM_PASS_R;
    if (view)
    {
        if (frame == BV_ANIM_PANCAKE + 2) return '21.32 -4.80 -6.63';
        if (frame == BV_ANIM_OVERHEAD_DIG + 2) return '14.41 -4.67 4.55';
        if (frame == BV_ANIM_HIGH_SAVE_L) return '17.34 4.24 6.59';
        if (frame == BV_ANIM_HIGH_SAVE_R) return '17.34 -4.24 6.59';
        if (frame == BV_ANIM_SAVE_L) return '17.99 4.84 -3.07';
        if (frame == BV_ANIM_SAVE_R) return '17.99 -4.84 -3.07';
        if (frame == BV_ANIM_DIVE + 8) frame = BV_ANIM_PASS;
        if (frame == BV_ANIM_SLIDE_L + 6) frame = BV_ANIM_PASS_L;
        if (frame == BV_ANIM_SLIDE_R + 6) frame = BV_ANIM_PASS_R;
        if (frame == BV_ANIM_PASS_L) return '11.93 5.60 -2.43';
        if (frame == BV_ANIM_PASS_R) return '12.35 -5.39 -2.32';
        if (frame == BV_ANIM_PASS_LOW) return '12.98 0.10 -4.05';
        if (frame == BV_ANIM_PASS || frame == BV_ANIM_BUMP_SET) return '12.68 0.17 -2.49';
        if (frame == BV_ANIM_FLOAT_SERVE) return '21.67 -4.70 1.77';
        // Every jumping hit comes out of the same swing.
        return '22.01 -4.72 1.25';
    }
    if (frame == BV_ANIM_PANCAKE + 2) return '34.42 -4.21 -15.88';
    if (frame == BV_ANIM_OVERHEAD_DIG + 2) return '-1.36 -4.37 48.70';
    if (frame == BV_ANIM_HIGH_SAVE_L) return '21.49 6.38 43.89';
    if (frame == BV_ANIM_HIGH_SAVE_R) return '21.49 -6.38 43.89';
    if (frame == BV_ANIM_SAVE_L) return '32.38 7.14 13.8';
    if (frame == BV_ANIM_SAVE_R) return '32.38 -7.14 13.8';
    if (frame == BV_ANIM_DIVE + 8) return '29.64 0.03 -12.01';
    if (frame == BV_ANIM_SLIDE_L + 6) return '15.76 21.81 0.33';
    if (frame == BV_ANIM_SLIDE_R + 6) return '15.78 -21.60 0.48';
    if (frame == BV_ANIM_PASS_L) return '20.98 13.04 14.89';
    if (frame == BV_ANIM_PASS_R) return '21.01 -11.85 15.97';
    if (frame == BV_ANIM_PASS_LOW) return '28.10 0 5.32';
    if (frame == BV_ANIM_PASS || frame == BV_ANIM_BUMP_SET) return '23.75 0.05 14.42';
    if (frame == BV_ANIM_FLOAT_SERVE) return '16.47 -3.86 47.98';
    return '6.04 -4.79 53.93';
};

float(float lane) BV_PlatformFrame =
{
    if (lane == BV_LANE_LEFT) return BV_ANIM_PASS_L;
    if (lane == BV_LANE_RIGHT) return BV_ANIM_PASS_R;
    if (lane == BV_LANE_LOW) return BV_ANIM_PASS_LOW;
    if (lane == BV_LANE_BUMP) return BV_ANIM_BUMP_SET;
    return BV_ANIM_PASS;
};

float(entity player, float swung) BV_HitFrame =
{
    if (player.bv_kind == BV_ROLL) return BV_ANIM_ROLL;
    if (!swung) return BV_ANIM_FLOAT_SERVE;
    if (player.bv_kind == BV_SPIKE && player.bv_anim_cut < 0) return BV_ANIM_CUT_AWAY;
    if (player.bv_kind == BV_SPIKE && player.bv_anim_cut > 0) return BV_ANIM_CUT;
    return BV_ANIM_SPIKE;
};

// The body and the shorter first-person arms have distinct wrist paths.
// Centers measured on the decoded meshes relative to the feet origin or
// the camera. The thumbs support the lower face while the finger pads close.
vector(float lane, float view, float lift) BV_SetPocket =
{
    local vector dish, push;
    if (view)
    {
        dish = '13.11 0 -1.03';
        push = '15.95 0 4.56';
        if (lane == BV_LANE_LOW) { dish = '14.44 0 -1.62'; push = '17.4 0 3.84'; }
        if (lane == BV_LANE_BACK) push = '12.1 0 4';
    }
    else
    {
        dish = '7.95 0 33.28';
        push = '11.5 0 51.46';
        if (lane == BV_LANE_LOW) { dish = '9.5 0 29.38'; push = '14.1 0 45.45'; }
        if (lane == BV_LANE_BACK) push = '-1.5 0 52.96';
    }
    return dish + (push - dish) * lift;
};

// Match the signed axes of the six pressure poses in ball_assets.py.
// Choose once on arrival so a spinning panel cannot flip the dent mid-set.
float(vector down) BV_SetCap =
{
    if (fabs(down_x) > fabs(down_y) && fabs(down_x) > fabs(down_z))
    {
        if (down_x > 0) return 1;
        return 2;
    }
    if (fabs(down_y) > fabs(down_z))
    {
        if (down_y > 0) return 3;
        return 4;
    }
    if (down_z > 0) return 5;
    return 6;
};

entity() BV_ContactShell =
{
    local entity shell;
    shell = spawn();
    shell.classname = "contact_shell";
    shell.movetype = MOVETYPE_NONE;
    shell.solid = SOLID_NOT;
    shell.effects = BV_EF_NOSHADOW;
    setmodel(shell, "progs/bv_ball.iqm");
    shell.modelindex = 0;
    return shell;
};

void() BV_EndContactDisplay =
{
    if (bv_display_actor == world) return;
    bv_ball.modelindex = bv_display_model;
    bv_display_world.modelindex = bv_display_view.modelindex = 0;
    bv_display_world.nodrawtoclient = bv_display_view.viewmodelforclient = world;
    bv_display_actor = world;
};

void(entity player, vector contact) BV_BeginContactDisplay =
{
    local vector down, left;
    if (bv_display_world == world)
    {
        bv_display_world = BV_ContactShell();
        bv_display_view = BV_ContactShell();
    }
    BV_EndContactDisplay();
    bv_display_actor = player;
    bv_display_kind = player.bv_kind;
    bv_display_lane = player.bv_pass_lane;
    if (bv_display_kind == BV_SET && (player.bv_set_drift == BV_ANIM_JUMP_BACK_L ||
        player.bv_set_drift == BV_ANIM_JUMP_BACK_R)) bv_display_lane = BV_LANE_BACK;
    bv_display_frame = BV_PlatformFrame(bv_display_lane);
    if (bv_display_kind == BV_PASS && player.bv_seam_frame)
        bv_display_frame = player.bv_seam_frame;
    if (bv_display_kind == BV_PASS && player.bv_rescue_frame)
        bv_display_frame = player.bv_rescue_frame;
    if (bv_display_kind == BV_BLOCK)
    {
        bv_display_frame = BV_ANIM_REDIRECT + 2;
        if (player.bv_joust_at) bv_display_frame = BV_ANIM_JOUST;
        if (player.bv_challenge) bv_display_frame = BV_ANIM_CHALLENGE;
    }
    else if (bv_display_kind != BV_PASS && bv_display_kind != BV_SET)
        bv_display_frame = BV_HitFrame(player, !(player.flags & FL_ONGROUND) &&
            (bv_display_kind != BV_SERVE || player.bv_serve_style == BV_TOPSPIN_SERVE));
    bv_display_entry = contact;
    bv_display_model = bv_ball.modelindex;
    left = BV_Cross(bv_visual_up, bv_visual_forward);
    down_x = -bv_visual_forward_z;
    down_y = -left_z;
    down_z = -bv_visual_up_z;
    bv_set_cap = BV_SetCap(down);
    bv_ball.modelindex = 0;
    bv_display_world.modelindex = bv_display_model;
    if (!player.bv_isbot)
    {
        bv_display_world.nodrawtoclient = player;
        bv_display_view.viewmodelforclient = player;
        bv_display_view.modelindex = bv_display_model;
    }
};

vector(vector delta) BV_CameraSpace =
{
    local vector point;
    point_x = delta * v_forward;
    point_y = -(delta * v_right);
    point_z = delta * v_up;
    return point;
};

vector(float view, float lift) BV_ContactPoint =
{
    local vector pocket;
    if (bv_display_kind == BV_SET) return BV_SetPocket(bv_display_lane, view, lift);
    pocket = BV_ReboundPoint(bv_display_frame, view);
    if (bv_display_frame == BV_ANIM_SPIKE || bv_display_frame == BV_ANIM_ROLL ||
        bv_display_frame == BV_ANIM_CUT || bv_display_frame == BV_ANIM_CUT_AWAY ||
        bv_display_frame == BV_ANIM_FLOAT_SERVE || bv_display_frame == BV_ANIM_CHALLENGE || bv_display_frame == BV_ANIM_PANCAKE + 2)
        pocket_y = pocket_y * BV_HandSign(bv_display_actor);
    return pocket;
};

vector(vector entry, vector pocket, vector flight, float age, float view) BV_ContactPath =
{
    local float t, contact_at, release_at, leave_at, lag;
    // The redirect already intersects the raised hands on court. Only
    // the shorter view rig needs to blend back to the outgoing flight.
    if (bv_display_kind == BV_BLOCK)
    {
        if (!view) return flight;
        return pocket + (flight - pocket) * BV_Smooth(age / 0.10);
    }
    if (bv_display_kind != BV_SET)
    {
        if (bv_display_kind == BV_SERVE && bv_display_frame == BV_ANIM_FLOAT_SERVE)
        {
            // The float load ends at impact. Follow the outgoing flight now,
            // removing any remaining rig offset over the first camera blend.
            return flight + (pocket - entry) * (1 - BV_Smooth(age / 0.10));
        }
        contact_at = 0.09;
        release_at = 0.10;
        if (bv_display_kind == BV_SPIKE)
        {
            contact_at = 0.04;
            release_at = 0.05;
        }
        leave_at = release_at * 2.1;
        if (bv_display_actor.bv_dive_until > bv_display_actor.bv_last_contact)
        {
            // The reaching arms have already arrived. Only the view rig
            // needs to bridge the difference in camera-space reach.
            if (!view) return flight;
            contact_at = 0.025;
            release_at = 0.035;
            leave_at = 0.105;
        }
        if (bv_display_frame == BV_ANIM_SPIKE || bv_display_frame == BV_ANIM_ROLL ||
            bv_display_frame == BV_ANIM_CUT || bv_display_frame == BV_ANIM_CUT_AWAY)
        {
            // The jumping swing arrives with the ball and drives straight on.
            // Only an early hit has to wait for the arm to catch up.
            lag = 0;
            if (bv_display_actor.bv_swing_hit == bv_display_actor.bv_last_contact)
                lag = bv_display_actor.bv_swing_lag;
            contact_at = BV_Clamp(lag * BV_SWING_CATCH_UP / (lag + BV_SWING_CATCH_UP), 0.014, 0.04);
            release_at = contact_at + 0.006;
            leave_at = release_at + 0.025;
            // The first-person hands are not where the body's are, so that
            // ball needs longer to rejoin the real flight.
            if (view) leave_at = 0.105;
        }
        if (age < contact_at) return entry + (pocket - entry) * (age / contact_at);
        t = BV_Clamp((age - release_at) / (leave_at - release_at), 0, 1);
        return pocket + (flight - pocket) * (t * (1 + t - t*t));
    }
    // Brake into the pads during the blend into the dish. The wrists start
    // driving on the next 100 ms sample, then the ball peels away from them.
    t = BV_Clamp(1 - age / 0.09, 0, 1);
    if (t > 0) return pocket + (entry - pocket) * (t * t);
    return pocket + (flight - pocket) * BV_Smooth((age - 0.13) / 0.19);
};

vector(float lift) BV_ViewContactPoint =
{
    local vector pocket;
    local float fov, scale;
    pocket = BV_ContactPoint(TRUE, lift);
    // QSS-M shortens viewmodel mesh X at wide FOVs but leaves the
    // entity origin alone. Apply that same projection to the wrist depth.
    fov = cvar("fov");
    scale = cvar("cl_gun_fovscale");
    if (!fov) { fov = 100; scale = 1; }
    if (fov > 90 && scale > 0)
    {
        fov = fov * BV_PI / 360;
        pocket_x = pocket_x * cos(fov) / (sin(fov) * scale);
    }
    return pocket;
};

void() BV_DrawContact =
{
    local float age, lift;
    local vector pocket, eye, entry, flight, axis, up;
    if (bv_display_actor == world) return;
    age = time - bv_display_actor.bv_last_contact;
    if (bv_ball_state != BV_LIVE || (bv_last_player != bv_display_actor && bv_display_frame != BV_ANIM_JOUST &&
        bv_display_frame != BV_ANIM_CHALLENGE) ||
        bv_display_actor.bv_kind != bv_display_kind || age >= 0.32 || age < 0 ||
        (bv_display_kind != BV_SET && age >= 0.21) ||
        (bv_display_kind == BV_SPIKE && age >= 0.105))
    {
        BV_EndContactDisplay();
        return;
    }
    // Several fixed flight steps can run between impact and the first
    // draw. Begin the palm offset at the first published position.
    if (age == 0 && bv_display_kind == BV_SERVE && bv_display_frame == BV_ANIM_FLOAT_SERVE)
        bv_display_entry = bv_ball.origin;
    lift = BV_Clamp((age - 0.1) / 0.1, 0, 1);
    pocket = BV_ContactPoint(FALSE, lift);
    pocket = bv_display_actor.origin + BV_Heading(bv_display_actor.angles_y) * pocket_x +
        BV_Heading(bv_display_actor.angles_y + 90) * pocket_y + '0 0 1' * pocket_z;
    setorigin(bv_display_world, BV_ContactPath(bv_display_entry, pocket, bv_ball.origin, age, FALSE));
    // Match the HUD and sand shadow to the court view.
    bv_ball_position = bv_display_world.origin;
    bv_display_world.angles = bv_ball.angles;
    bv_display_world.frame = 0;
    // Lead the return to round by one model blend.
    if (bv_display_kind == BV_SET && age < 0.10) bv_display_world.frame = bv_set_cap;
    if (bv_display_actor.bv_isbot) return;

    // QSS-M draws this entity in the same coordinate system and depth
    // range as the fingers, even while the setter looks up at the ball.
    makevectors(bv_display_actor.v_angle);
    eye = bv_display_actor.origin + bv_display_actor.view_ofs;
    entry = BV_CameraSpace(bv_display_entry - eye);
    flight = BV_CameraSpace(bv_ball.origin - eye);
    pocket = BV_ViewContactPoint(lift);
    // A low or late receive can put the physical contact below the
    // camera rig. Approach the near face of the forearms from above.
    if (bv_display_kind == BV_PASS && age < 0.09)
    {
        if (entry_x < pocket_x + 9) entry_x = pocket_x + 9;
        if (entry_z < pocket_z + 2) entry_z = pocket_z + 2;
    }
    setorigin(bv_display_view, BV_ContactPath(entry, pocket, flight, age, TRUE));
    bv_display_view.frame = bv_display_world.frame;
    axis = BV_CameraSpace(bv_visual_forward);
    up = BV_CameraSpace(bv_visual_up);
    bv_display_view.angles = BV_BallAngles(axis, up, bv_display_view.angles);
};
