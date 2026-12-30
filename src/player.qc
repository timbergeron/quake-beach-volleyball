// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
void() BV_PlayTestInput;
void() BV_PlayTestObserve;
void() BV_BotTestInput;
void() BV_BotTestObserve;
void() BV_ReceiveTestInput;
void() BV_ReceiveTestObserve;

/* Shot recipes expose continuous power/arc/spin while sharing the forces.
 * Pitch at preparation adds a small launch-angle adjustment. Looking at the
 * incoming ball after preparation does not change the stored shot direction.
 */
void(entity player, vector contact) BV_BuildShot =
{
    local vector heading, launch_velocity, spin;
    local float charge, arc, speed, angle, apex, top;
    bv_shot_float = 0;
    bv_shot_phase = 0;
    if (player.bv_serve_contact)
    {
        BV_BuildServe(player, contact);
        return;
    }
    if (BV_IsReceiving(player))
    {
        BV_BuildReceive(player, contact);
        return;
    }
    if (player.bv_isbot)
    {
        BV_BotBuildShot(player, contact);
        return;
    }
    speed = 0;
    angle = 0;
    launch_velocity = '0 0 0';
    heading = player.bv_aim;
    if (vlen(heading) < 0.5) heading = BV_Heading(player.v_angle_y);
    charge = BV_Clamp(player.bv_charge, 0, 1);
    arc = BV_Clamp(player.bv_arc, 0, 1);
    top = player.bv_topspin;
    bv_shot_kind = BV_PASS;
    if (player.bv_action == 2 && !(player.flags & FL_ONGROUND) &&
             contact_z > BV_NET_HEIGHT && player.bv_aim * BV_Heading(player.v_angle_y) >= -0.25)
    {
        bv_shot_kind = BV_ROLL;
        speed = 100 + charge * 220;
        angle = 15 + arc * 65;
        top = top * 0.4;
    }
    else if (player.bv_action == 2)
    {
        bv_shot_kind = BV_SET;
        apex = 65 + arc * 165;
        launch_velocity = heading * (12 + charge * 125);
        launch_velocity_z = sqrt(2 * BV_Clamp(autocvar_bv_gravity, 100, 800) * apex);
        top = top * 0.08;
    }
    else if (contact_z > player.origin_z + 36 &&
             (!(player.flags & FL_ONGROUND) || contact_z > BV_NET_HEIGHT))
    {
        bv_shot_kind = BV_SPIKE;
        speed = 190 + charge * 530;
        angle = BV_Clamp(-38 + arc * 93 + player.bv_depth * 28 +
            BV_Clamp(-player.bv_last_pitch, -12, 12), -75, 70);
    }
    else
    {
        apex = 32 + arc * 130;
        launch_velocity = heading * (45 + charge * 180);
        launch_velocity_z = sqrt(2 * BV_Clamp(autocvar_bv_gravity, 100, 800) * apex);
        top = top * 0.12;
    }
    if (speed > 0)
    {
        angle = angle * BV_PI / 180;
        launch_velocity = heading * (cos(angle) * speed);
        launch_velocity_z = sin(angle) * speed;
    }
    /* Depth changes travel independently of preparation/power. Attacks keep
     * their arm speed and change angle; softer strokes retain their set arc.
     */
    if (bv_shot_kind != BV_SPIKE)
    {
        launch_velocity_x = launch_velocity_x * (1 + player.bv_depth * 0.5);
        launch_velocity_y = launch_velocity_y * (1 + player.bv_depth * 0.5);
    }
    /* Sidespin bends the flight; cut/wrist direction is the stored heading.
     * Topspin rotates about the lateral axis and causes downward lift.
     */
    /* At yaw zero, camera-right is -Y: positive control bends right. */
    spin = '0 0 1' * (-player.bv_sidespin * 24);
    spin = spin + BV_Cross('0 0 1', heading) * (top * 28);
    if (bv_shot_kind == BV_SET) spin = spin * 0.12;
    if (bv_shot_kind == BV_PASS) spin = spin * 0.35;
    bv_shot_velocity = launch_velocity;
    bv_shot_spin = spin;
};

// Read bot placement from the chosen target and real exit direction. A
// human's aim remains the stored preparation direction, independent of spin.
float(entity player) BV_CutFinish =
{
    local vector approach, aim, turn;
    if (player.bv_kind != BV_SPIKE) return 0;
    approach = player.bv_swing_aim;
    aim = player.bv_aim;
    if (player.bv_isbot)
    {
        if (fabs(player.bv_shot_target_x) > 105) return 0;
        approach = BV_Heading(player.angles_y);
        aim = bv_contact_velocity;
        aim_z = 0;
        aim = normalize(aim);
    }
    else if (player.bv_depth >= -0.2) return 0;
    if (approach * aim >= 0.94) return 0;
    turn = BV_Cross(approach, aim);
    if (turn_z * BV_HandSign(player) < 0) return -1;
    return 1;
};

float(entity player, vector point) BV_WidePlatform =
{
    return fabs(point_y) > 82 && point_z < player.origin_z + 17 &&
        (point_y * player.velocity_y > 2400 || fabs(point_y - player.origin_y) > 12) &&
        (player.flags & FL_ONGROUND) && player.bv_dive_until <= time && !BV_HardDrive(player);
};

void(entity player, vector contact) BV_RecordStrike;
void(entity player, vector contact) BV_Contact =
{
    local vector cut_direction;
    local float after_block, driven, seam, platform;
    platform = BV_ReachFrame(player);
    driven = BV_HardDrive(player);
    seam = (player == bv_seam_owner && player.bv_low_until > time);
    after_block = bv_touch_was_block;
    player.bv_receive_contact = BV_IsReceiving(player);
    if (!BV_MatchContact(player))
    {
        player.bv_receive_contact = FALSE;
        return;
    }
    BV_EndContactDisplay();
    BV_ResolveContact(player, contact);
    player.bv_contact_latched = TRUE;
    player.bv_latch_offset = bv_hand_position - player.origin;
    player.bv_latch_radius = bv_hand_radius;
    BV_ReadPlatform(player);
    player.bv_flinch_at = 0;
    player.bv_recoil = 0;
    player.bv_folding = 0;
    player.bv_knee_pop = player.bv_set_drift = 0;
    player.bv_bump_slide = player.bv_fall = player.bv_transition = 0;
    player.bv_step_set = player.bv_running_bump = player.bv_wide_receive = 0;
    player.bv_finish_started = 0;
    if (bv_shot_kind == BV_PASS)
    {
        player.bv_finish_started = time;
        if (!seam && player.bv_receive_contact && !driven && !player.bv_rescue_frame &&
            BV_WidePlatform(player, contact))
        {
            player.bv_wide_receive = BV_ANIM_RISE_R;
            player.bv_seam_frame = BV_ANIM_SEAM_R;
            cut_direction = BV_Heading(player.v_angle_y + 90);
            if (contact_y * cut_direction_y > 0)
            {
                player.bv_wide_receive = BV_ANIM_RISE_L;
                player.bv_seam_frame = BV_ANIM_SEAM_L;
            }
            seam = TRUE;
        }
        if (seam) player.bv_pass_lane = BV_LANE_LOW;
        else player.bv_seam_frame = 0;
        if (player.bv_dive_until > time)
        {
            player.bv_rescue_frame = BV_DiveFrame(player);
            if (player.bv_rescue_frame == BV_ANIM_DIVE + 8 && fabs(contact_x) > 212 &&
                player.bv_dive_direction_x * contact_x > 70)
            {
                player.bv_skid_at = time;
                player.bv_slide_velocity = player.bv_dive_direction * 248;
                player.bv_dive_until = time + 0.32;
                player.bv_dive_ready = player.bv_dive_until + 0.67;
            }
        }
        else if (platform == BV_ANIM_DOUBLE_KNEE || platform == BV_ANIM_CHEST_BUMP || platform == BV_ANIM_TWIST_L || platform == BV_ANIM_TWIST_R)
        {
            player.bv_rescue_frame = platform;
            if (platform == BV_ANIM_CHEST_BUMP || platform == BV_ANIM_DOUBLE_KNEE) player.bv_pass_lane = BV_LANE_BUMP;
        }
        else if (BV_ReachFrame(player) == BV_ANIM_OVERHEAD_DIG + 2)
            player.bv_rescue_frame = BV_ANIM_OVERHEAD_DIG + 2;
        else if (player.bv_rescue_frame == BV_ANIM_KNEE_SAVE ||
            (!player.bv_isbot && bv_match && bv_touches == 2 && (player.flags & FL_ONGROUND) &&
             !player.bv_rescue_frame && contact_z < player.origin_z + 12))
        {
            player.bv_pass_lane = BV_LANE_LOW;
            player.bv_rescue_frame = BV_ANIM_KNEE_SAVE;
        }
        else if (driven && (player.flags & FL_ONGROUND))
        {
            player.bv_rescue_frame = BV_ANIM_DIG;
            player.bv_recoil = BV_Clamp((vlen(bv_ball.velocity) - 425) / 180, 0, 1);
            if (player.bv_recoil > 0.25)
            {
                cut_direction = bv_ball.velocity;
                cut_direction_z = 0;
                player.velocity = player.velocity * 0.25 + normalize(cut_direction) * (player.bv_recoil * 60);
            }
        }
        else if (player.bv_rescue_frame)
        {
            player.bv_runout = player.velocity;
            player.bv_runout_z = 0;
        }
        else if (bv_match && bv_touches == 2 && !after_block)
        {
            player.bv_pass_lane = BV_LANE_BUMP;
            if (player.bv_bump_lane || (!player.bv_isbot && fabs(player.velocity_y) > 75 &&
                fabs(player.origin_x) < 94 && player.velocity * player.bv_aim > 0))
            {
                player.bv_running_bump = TRUE;
                if (fabs(contact_y) >= 86 && fabs(player.velocity_y) > 112 &&
                    contact_y * player.velocity_y > 0 && fabs(player.origin_x) >= 30)
                    player.bv_bump_slide = TRUE;
                player.bv_slide_velocity = player.velocity;
                player.bv_slide_velocity_z = 0;
                player.bv_bump_lane = 0;
            }
            // A manual reverse bump keeps the player's locked aim.
            if (!player.bv_isbot && (player.flags & FL_ONGROUND) &&
                player.velocity * BV_Heading(player.v_angle_y) > 55 &&
                player.bv_aim * BV_Heading(player.v_angle_y) < -0.35)
                player.bv_rescue_frame = BV_ANIM_CHASE_BUMP;
        }
        // A balanced first touch leaves the front leg loaded for the approach.
        // Stretched seam saves, hard drives and diving contacts still need a brace.
        if (player.bv_receive_contact && player.bv_pass_lane == BV_LANE_LOW &&
            !seam && !player.bv_rescue_frame && (player.flags & FL_ONGROUND) &&
            vlen(player.velocity) < 96 && !after_block)
            player.bv_knee_pop = TRUE;
        if (player.bv_rescue_frame == BV_ANIM_DIG || player.bv_pass_lane == BV_LANE_LOW)
            player.bv_low_until = time + 0.65;
    }
    if (bv_shot_kind == BV_SET)
    {
        player.bv_finish_started = time;
        if (!(player.flags & FL_ONGROUND)) player.bv_pass_lane = BV_LANE_JUMP;
        else if (vlen(player.bv_aim) > 0.5 && player.bv_aim * BV_Heading(player.v_angle_y) < -0.25)
            player.bv_pass_lane = BV_LANE_BACK;
        else if (fabs(contact_y) > 60 && (player.velocity * BV_Heading(player.v_angle_y) < -24 ||
            player.bv_step_set_until > time))
        {
            player.bv_step_set = TRUE;
            player.bv_pass_lane = BV_LANE_FRONT;
        }
    }
    player.bv_timing = 0;
    if (player.bv_serve_contact) player.bv_timing = BV_ServeTiming(player);
    if (player.bv_receive_contact) player.bv_timing = BV_ReceiveTiming(player);
    setorigin(bv_ball, contact);
    bv_ball.velocity = bv_contact_velocity;
    bv_ball_spin = bv_contact_spin;
    bv_ball_float = bv_shot_float;
    bv_ball_phase = bv_shot_phase;
    bv_ball_state = BV_LIVE;
    bv_live_time = 0;
    bv_toss_actor = world;
    player.bv_on_two = player.bv_early_swing = 0;
    bv_last_player = player;
    bv_holder = world;
    player.bv_last_contact = time;
    player.bv_armed_until = 0;
    player.bv_preparing = 0;
    player.bv_serve_contact = 0;
    player.bv_receive_contact = FALSE;
    player.bv_receive_committed = FALSE;
    player.bv_aim_locked = FALSE;
    player.bv_kind = bv_shot_kind;
    player.bv_strike_drift = '0 0 0';
    player.bv_brace_side = 0;
    if (player.bv_pass_lane == BV_LANE_JUMP && bv_shot_kind == BV_SET)
    {
        // Choose the outside foot once, in model space, before the bot turns to cover.
        cut_direction = player.velocity;
        cut_direction_z = 0;
        player.bv_strike_drift = normalize(cut_direction) * BV_Clamp(vlen(cut_direction), 0, 100);
        if (vlen(cut_direction) >= 22)
        {
            player.bv_set_drift = BV_ANIM_DRIFT_L;
            if (cut_direction * BV_Heading(player.angles_y + 90) < 0)
                player.bv_set_drift = BV_ANIM_DRIFT_R;
        }
    }
    // A moving setter can push behind the head without changing landing foot.
    if (bv_shot_kind == BV_SET && player.bv_pass_lane == BV_LANE_JUMP &&
        player.bv_aim * BV_Heading(player.v_angle_y) < -0.25)
    {
        if (player.bv_set_drift == BV_ANIM_DRIFT_R) player.bv_set_drift = BV_ANIM_JUMP_BACK_R;
        else player.bv_set_drift = BV_ANIM_JUMP_BACK_L;
    }
    if (bv_shot_kind == BV_SPIKE && !(player.flags & FL_ONGROUND))
    {
        cut_direction = player.velocity;
        cut_direction_z = 0;
        player.bv_strike_drift = normalize(cut_direction) * BV_Clamp(vlen(cut_direction), 0, 82);
        // A fast cross-body swing needs a free leg and a hand on landing.
        if (fabs(cut_direction * BV_Heading(player.angles_y + 90)) > 46)
        {
            if (fabs(cut_direction * BV_Heading(player.angles_y + 90)) > 100)
                player.bv_fall = TRUE;
            player.bv_brace_side = 1;
            if (cut_direction * BV_Heading(player.angles_y + 90) < 0) player.bv_brace_side = -1;
        }
    }
    if (player.bv_kind == BV_SPIKE && cvar("bv_matchtest") &&
        (player.bv_isbot || cvar("bv_matchtest") == 5))
        BV_RecordStrike(player, contact);
    player.bv_anim_cut = BV_CutFinish(player);
    player.bv_scissor = (player.bv_kind == BV_SPIKE && !player.bv_brace_side &&
        !player.bv_anim_cut && vlen(bv_contact_velocity) > 400 &&
        player.bv_strike_drift * BV_Heading(player.angles_y) > 22);
    // Sample before the remaining fixed steps advance the ball past the palm.
    if (cvar("bv_matchtest") == 6 && player.bv_kind == BV_SERVE)
        dprint("BEACH HOP gap=", ftos(vlen(contact - bv_hand_position)), "\n");
    BV_BeginContactDisplay(player, contact);
    player.bv_quality = bv_contact_quality;
    player.bv_contact_note = bv_contact_reason;
    player.bv_feedback_at = time;
    player.bv_contact_side = 1;
    if (player.origin_x <= 0) player.bv_contact_side = -1;
    player.bv_last_result = 0;
    player.bv_last_speed = vlen(bv_contact_velocity) / 32;
    player.bv_message = "CONTACT";
    player.bv_recovery = 0.24;
    if (player.bv_kind == BV_SET) player.bv_recovery = 0.28;
    if (player.bv_kind == BV_ROLL) player.bv_recovery = 0.36;
    if (player.bv_kind == BV_SPIKE) player.bv_recovery = 0.5;
    if (player.bv_kind == BV_SERVE) player.bv_recovery = 0.45;
    if (player.bv_dive_until > time) player.bv_recovery = 0.75;
    player.bv_recover_until = time + player.bv_recovery;
    BV_ContactFeedback(player);
};

void(entity player) BV_ReadyServe =
{
    BV_ResetBlock(player);
    local vector position;
    BV_EquipAthlete(player);
    BV_EndContactDisplay();
    BV_ClearContactLatches();
    bv_sand_velocity = bv_sand_impact = '0 0 0';
    bv_holder = player;
    bv_ball_state = BV_HELD;
    bv_carry_start = time;
    bv_live_time = 0;
    bv_ball.velocity = '0 0 0';
    bv_ball_spin = '0 0 0';
    bv_ball_float = 0;
    bv_ball_phase = 0;
    BV_ResetBallRotation();
    bv_ball.angles = '0 0 0';
    bv_last_player = world;
    bv_feeder = player;
    bv_next_feed = 0;
    bv_net_touched = 0;
    bv_under_net = 0;
    bv_antenna_touched = FALSE;
    player.bv_mode = 0;
    player.bv_preparing = 0;
    player.bv_armed_until = 0;
    player.bv_serve_contact = 0;
    player.bv_receive_contact = FALSE;
    player.bv_receive_committed = FALSE;
    player.bv_receiving = FALSE;
    player.bv_aim_locked = 0;
    player.bv_charge = 0;
    player.bv_timing = 0;
    player.bv_last_result = 0;
    player.bv_feedback_at = -100;
    player.bv_preview_result = 0;
    player.bv_preview_next = 0;
    if (player.bv_marker != world) player.bv_marker.modelindex = 0;
    player.bv_dive_until = 0;
    BV_ResetAnimation(player);
    player.bv_last_contact = -1;
    player.bv_recover_until = 0;
    player.view_ofs = '0 0 27';
    player.punchangle = '0 0 0';
    if (fabs(player.origin_x) < BV_HALF_LENGTH + 20)
    {
        position = player.origin;
        if (position_x <= 0) position_x = -288;
        else position_x = 288;
        position_z = 24;
        setorigin(player, position);
        player.velocity = '0 0 0';
        player.bv_footing = 1;
        player.v_angle_y = 0;
        if (position_x > 0) player.v_angle_y = 180;
        player.angles_y = player.v_angle_y;
        player.fixangle = TRUE;
    }
    bv_toss_actor = world;
    setorigin(bv_ball, BV_CarryPoint(player));
    player.bv_message = "SERVE - choose position; hold LMB, release to strike";
};

void(entity player, float automatic) BV_Feed =
{
    local vector start, target, launch_velocity;
    local float side, angle, speed;
    local vector heading;
    if (!player.bv_isplayer) return;
    BV_EquipAthlete(player);
    bv_toss_actor = world;
    heading = '0 0 0';
    BV_EndContactDisplay();
    BV_ClearContactLatches();
    bv_sand_velocity = bv_sand_impact = '0 0 0';
    if (!player.bv_mode) player.bv_mode = 1;
    side = 1;
    if (player.origin_x > 0) side = -1;
    target = player.origin + '0 0 22';
    target_x = target_x + side * 18;
    start = target;
    if (player.bv_mode == 1)
    {
        start_x = side * 288;
        start_y = BV_Clamp(player.origin_y * 0.5, -100, 100);
        start_z = 98;
        speed = 480;
        angle = 15;
        if (player.bv_serve_style == BV_TOPSPIN_SERVE)
        {
            start_z = 103;
            speed = 680;
            angle = 7;
        }
        heading = target - start;
        heading_z = 0;
        heading = normalize(heading);
        launch_velocity = heading * (cos(angle * BV_PI / 180) * speed) +
            '0 0 1' * (sin(angle * BV_PI / 180) * speed);
        player.bv_message = "RECEIVE - aim platform; release at hands; F/V cushion";
    }
    else
    {
        start_x = player.origin_x + side * 30;
        start_z = 195;
        target_z = player.origin_z + 48;
        launch_velocity = BV_BallisticVelocity(start, target, 220);
        player.bv_message = "SET - hold RMB; release as the ball reaches your hands";
        if (player.bv_mode == 3)
            player.bv_message = "ATTACK - jump, then release LMB or RMB for a roll";
    }
    setorigin(bv_ball, start);
    bv_ball.velocity = launch_velocity;
    bv_ball_spin = '0 0 0';
    bv_ball_float = 0;
    bv_ball_phase = random() * 2 * BV_PI;
    BV_ResetBallRotation();
    bv_ball.angles = '0 0 0';
    if (player.bv_mode == 1)
    {
        if (player.bv_serve_style == BV_TOPSPIN_SERVE)
            bv_ball_spin = BV_Cross('0 0 1', heading) * 110;
        else bv_ball_float = 1;
    }
    bv_ball_state = BV_LIVE;
    bv_live_time = 0;
    bv_holder = world;
    bv_last_player = world;
    bv_feeder = player;
    bv_next_feed = 0;
    bv_net_touched = 0;
    bv_under_net = 0;
    bv_antenna_touched = FALSE;
    player.bv_armed_until = 0;
    player.bv_serve_contact = 0;
    player.bv_receive_committed = FALSE;
    player.bv_receive_contact = FALSE;
    player.bv_last_contact = -1;
    player.bv_timing = 0;
    player.bv_recover_until = 0;
    if (!automatic || !player.bv_preparing)
    {
        player.bv_preparing = 0;
        player.bv_aim_locked = 0;
        player.bv_charge = 0;
    }
    player.bv_preview_result = 0;
    player.bv_preview_next = 0;
    player.bv_marker.modelindex = 0;
};

void(entity player, float action) BV_BeginPreparation =
{
    local vector palm;
    local float flight, run;
    player.bv_scoot = 0;
    player.bv_rescue_frame = 0;
    player.bv_runout = '0 0 0';
    player.bv_preparing = action;
    player.bv_action = action;
    player.bv_prepare_started = time;
    player.bv_charge = 0;
    player.bv_aim = BV_Heading(player.v_angle_y);
    player.bv_swing_aim = player.bv_aim;
    player.bv_pass_lane = BV_LANE_FRONT;
    player.bv_last_pitch = player.v_angle_x;
    player.bv_aim_locked = TRUE;
    player.bv_armed_until = 0;
    player.bv_receive_committed = FALSE;
    player.bv_read_direction = BV_ReadIncoming(player);
    if (bv_ball_state == BV_HELD && bv_holder == player)
    {
        player.bv_serve_contact = TRUE;
        bv_ball_state = BV_LIVE;
        bv_live_time = 0;
        setorigin(bv_ball, BV_CarryPoint(player));
        bv_toss_actor = player;
        bv_toss_lift = player.bv_aim * (22 - BV_CARRY_FORWARD) + '0 0 1' * (43 - BV_CARRY_HEIGHT);
        // Keep the first blend on the guide palm. After release bring the
        // float toss over the standing shoulder, preserving the timing gauge.
        palm = BV_ReboundPoint(BV_ANIM_FLOAT_SERVE, FALSE);
        palm_y = palm_y * BV_HandSign(player);
        bv_toss_drift = player.bv_aim * (palm_x - 22) + BV_Heading(vectoyaw(player.bv_aim) + 90) * palm_y;
        bv_toss_end = BV_ServeTime(player);
        bv_toss_height = player.origin_z + palm_z;
        bv_toss_drift_end = BV_Clamp(bv_toss_end - 0.08, 0.16, 0.26);
        bv_ball.velocity = '0 0 1' * BV_TossSpeed(player);
        if (player.bv_serve_style == BV_JUMP_FLOAT)
        {
            flight = BV_HopFlight();
            run = BV_Clamp(player.velocity * player.bv_aim, 0, 100) * bv_toss_end;
            // The server takes off on the next movement tick. The ball
            // reaches the contact window before the mathematical apex.
            if (player.bv_isbot)
                run = BV_Clamp(fabs(player.origin_x) - BV_HALF_LENGTH - 18, 0,
                    (bv_toss_end - flight) * BV_HOP_RUN) +
                    BV_Clamp(flight - frametime - BV_SERVE_EARLY_MANUAL, 0, flight) * BV_HOP_RUN;
            bv_toss_drift = bv_toss_drift + player.bv_aim * run;
            bv_toss_drift_end = bv_toss_end;
            bv_toss_height = bv_toss_height + BV_HOP_HEIGHT;
        }
        if (player.bv_serve_style == BV_TOPSPIN_SERVE)
        {
            palm = BV_ReboundPoint(BV_ANIM_SPIKE, FALSE);
            bv_toss_height = player.origin_z + BV_JUMP_HEIGHT + palm_z;
            bv_toss_drift_end = bv_toss_end;
            flight = BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800);
            run = 0;
            if (player.bv_isbot)
            {
                // Lead the ground approach and the remaining travel in flight.
                run = BV_Clamp(fabs(player.origin_x) - BV_HALF_LENGTH - 18, 0,
                    (bv_toss_end - flight) * BV_SERVE_RUN * 0.78) + flight * BV_SERVE_RUN;
            }
            else bv_ball.velocity = bv_ball.velocity + player.bv_aim *
                BV_Clamp(player.velocity * player.bv_aim, 0, 150);
            bv_toss_drift = player.bv_aim * (run + palm_x - 22) +
                BV_Heading(player.v_angle_y + 90) * (palm_y * BV_HandSign(player));
        }
        bv_ball_float = 0;
        bv_ball_phase = 0;
        player.bv_float_seed = random() * 2 * BV_PI;
        bv_holder = world;
    }
};

void(entity player) BV_Release =
{
    if (!player.bv_preparing) return;
    player.bv_charge = BV_Charge(player);
    player.bv_receive_committed = BV_IsReceiving(player);
    if (player.bv_receive_committed)
    {
        player.bv_release_error = BV_ReceiveError(player);
        player.bv_release_timing = 1 - BV_Smooth((fabs(player.bv_release_error) - 0.035) / 0.12);
    }
    player.bv_preparing = 0;
    player.bv_armed_until = time + 0.18;
};

void(entity player) BV_UpdatePreview =
{
    local vector contact, distance;
    local float side;
    if (player.bv_overlays && (player.bv_preparing || player.bv_armed_until > time))
    {
        if (time < player.bv_preview_next) return;
        player.bv_preview_next = time + 0.08;
        BV_ContactZone(player, bv_ball.origin);
        contact = bv_hand_position;
        BV_ResolveContact(player, contact);
        BV_PredictFlight(contact, bv_contact_velocity, bv_contact_spin, bv_shot_float, bv_shot_phase);
        player.bv_preview_landing = bv_landing;
        distance = bv_landing - contact;
        distance_z = 0;
        player.bv_preview_range = vlen(distance) / 32;
        player.bv_preview_height = bv_apex / 32;
        side = 1;
        if (player.origin_x <= 0) side = -1;
        player.bv_preview_result = BV_AttemptResult(bv_landing, side,
            bv_predict_net, bv_predict_under_net, bv_predict_antenna, bv_flight_time);
        setorigin(player.bv_marker, bv_landing + '0 0 1' * (BV_SAND_TOP + 0.2 - BV_RADIUS));
        /* The marker is a training overlay; its projected alias shadow would
         * otherwise cover this thin ring just above the playing surface.
         */
        player.bv_marker.effects = BV_EF_FULLBRIGHT | BV_EF_NOSHADOW;
        /* setmodel restores modelindex after hiding it between shots. */
        setmodel(player.bv_marker, "progs/bv_marker.mdl");
    }
    else
    {
        player.bv_marker.modelindex = 0;
        player.bv_preview_result = 0;
    }
};

void(entity player) BV_NetVisualSetup;
void() BV_NetVisualInput;
void() BV_NetVisualObserve;
void(entity player) BV_HandVisualSetup;
void(entity player) BV_ModelVisualSetup;
void() BV_HandVisualObserve;
void() BV_ModelVisualObserve;

// Select the brace from travel relative to the chest before committing.
// Looking around during the slide never swaps the planted hand.
void(entity player, vector direction) BV_SetDiveDirection =
{
    local float lateral, drop;
    player.bv_rescue_frame = 0;
    player.bv_low_until = time + 1.15;
    player.bv_dive_direction = direction;
    player.bv_getup_at = 0;
    player.bv_flying = player.bv_spill = 0;
    player.bv_slide_side = 0;
    lateral = direction * BV_Heading(player.v_angle_y + 90);
    if (lateral > 0.65) player.bv_slide_side = 1;
    if (lateral < -0.65) player.bv_slide_side = -1;
    // Commit to a flat palm only if the forward platform will be too high.
    drop = bv_ball.origin_z + bv_ball.velocity_z * 0.26 -
        0.5 * BV_Clamp(autocvar_bv_gravity, 100, 800) * 0.26 * 0.26;
    player.bv_overhead_at = player.bv_pancake = 0;
    // A brush behind the block may still be shoulder high when the
    // defender leaves the sand. Lead with the hand on the ball side.
    if (bv_ball_state == BV_LIVE && bv_touch_was_block && bv_touch_team == BV_Team(player) &&
        bv_ball.velocity_z < 0 && drop >= 30 && drop <= 52 &&
        (bv_ball.origin - player.origin) * direction > 32)
    {
        player.bv_slide_side = 0;
        player.bv_flying = BV_ANIM_FLY_L;
        if ((bv_ball.origin - player.origin) * BV_Heading(player.v_angle_y + 90) < 0)
            player.bv_flying = BV_ANIM_FLY_R;
        return;
    }
    if (player.bv_slide_side || bv_ball_state != BV_LIVE || bv_ball.velocity_z >= 0) return;
    if (direction * BV_Heading(player.v_angle_y) < 0.65) return;
    if (drop > -8 && drop < 10 && (bv_ball.origin - player.origin) * direction > 30)
        player.bv_pancake = TRUE;
};

// Follow a small fraction of the body's vertical travel. Never rotate
// the player's aim, change the hull or feed camera motion back into reach.
var float autocvar_bv_body_motion = 1;
void(entity player) BV_UpdateEyes =
{
    local float clip, drop, phase, target, rate;
    clip = player.bv_anim_clip;
    drop = 0;
    if (clip == BV_ANIM_APPROACH)
    {
        phase = (player.frame - clip) / (BV_ANIM_APPROACH_COUNT - 1);
        drop = 3.2 * BV_Smooth(phase / BV_APPROACH_CLOSE) *
            (1 - BV_Smooth((phase - BV_APPROACH_CLOSE) / (1 - BV_APPROACH_CLOSE)));
    }
    else if (clip == BV_ANIM_BLOCK_LOAD)
    {
        phase = (player.frame - clip) / (BV_ANIM_BLOCK_LOAD_COUNT - 1);
        drop = 4 * BV_Smooth(phase / 0.45) * (1 - BV_Smooth((phase - 0.45) / 0.55));
    }
    else if (clip == BV_ANIM_LAND || clip == BV_ANIM_ATTACK_LAND)
    {
        phase = (time - player.bv_anim_started) / 0.32;
        drop = 2.8 * BV_Smooth(phase / 0.36) * (1 - BV_Smooth((phase - 0.36) / 0.64));
    }
    else if (clip == BV_ANIM_PASS_LOAD || (clip >= BV_ANIM_PASS_SWING && clip < BV_ANIM_SET_LOAD))
    {
        drop = 1.6;
        if (clip == BV_ANIM_PASS_SWING_LOW || clip == BV_ANIM_PASS_LOW) drop = 3.6;
    }
    else if (clip == BV_ANIM_DOUBLE_KNEE || clip == BV_ANIM_BUMP_SLIDE)
        drop = 5;
    else if (clip == BV_ANIM_DIG && player.bv_recoil <= 0.25)
        drop = 3.6 * (1 - BV_Smooth((player.frame - clip) / 2));
    else if (clip == BV_ANIM_KNEE_DRIVE || clip == BV_ANIM_KNEE_SAVE || clip == BV_ANIM_DIG)
        drop = 4.5 * (1 - BV_Smooth((player.frame - clip - 3) / 2));
    target = 27 - drop * BV_Clamp(autocvar_bv_body_motion, 0, 1);
    rate = 32;
    if (player.bv_dive_until > time) target = 5;
    if (target == 5 || player.view_ofs_z < 22) rate = 120;
    player.view_ofs_z = player.view_ofs_z + BV_Clamp(target - player.view_ofs_z,
        -rate * frametime, rate * frametime);
};

void() PlayerPreThink =
{
    local float action, pulse, speed, blocking;
    local vector heading, horizontal;
    if (!self.bv_isplayer) return;
    if (cvar("bv_playtest")) BV_PlayTestInput();
    if (cvar("bv_matchtest")) BV_MatchTestInput();
    if (cvar("bv_bottest")) BV_BotTestInput();
    if (cvar("bv_blocktest")) BV_BlockTestInput();
    if (cvar("bv_receivetest")) BV_ReceiveTestInput();
    if (cvar("bv_netview")) BV_NetVisualInput();
    // A packet sent before cursor capture must not start or release a shot.
    if (self.bv_menu_active)
    {
        // An idle camera belongs to the menu; the saved aim returns on exit.
        self.v_angle = self.bv_menu_view_angles;
        self.v_angle_y = self.v_angle_y + sin((time - self.bv_menu_view_started) * 0.15) * 1.4;
        self.v_angle_x = self.v_angle_x + sin((time - self.bv_menu_view_started) * 0.11) * 0.35;
        self.fixangle = TRUE;
        self.button0 = self.button2 = self.button3 = 0;
        self.button4 = self.button5 = self.button7 = self.button8 = 0;
        self.impulse = 0;
    }
    BV_UpdateFooting(self);
    self.gravity = BV_Clamp(autocvar_bv_gravity, 100, 800) /
                   BV_Clamp(cvar("sv_gravity"), 1, 2000);
    pulse = self.impulse;
    self.impulse = 0;
    if (pulse == 10) self.bv_arc = BV_Clamp(self.bv_arc + 0.05, 0, 1);
    if (pulse == 11) self.bv_arc = BV_Clamp(self.bv_arc - 0.05, 0, 1);
    if (pulse == 12)
    {
        self.bv_sidespin = 0;
        self.bv_topspin = 0.35;
    }
    if (pulse == 13)
    {
        self.bv_topspin = self.bv_topspin + 0.5;
        if (self.bv_topspin > 1) self.bv_topspin = -1;
    }
    if (pulse == 40) self.bv_depth = BV_Clamp(self.bv_depth - 0.1, -1, 1);
    if (pulse == 41) self.bv_depth = BV_Clamp(self.bv_depth + 0.1, -1, 1);
    if (pulse == 42) self.bv_depth = 0;
    if (pulse == 43) self.bv_assisted = !self.bv_assisted;
    if (pulse == 44) self.bv_overlays = !self.bv_overlays;
    if (pulse == 45 && !self.bv_serve_contact)
    {
        if (self.bv_serve_style == BV_TOPSPIN_SERVE) self.bv_serve_style = BV_JUMP_FLOAT;
        else if (self.bv_serve_style == BV_JUMP_FLOAT) self.bv_serve_style = BV_FLOAT_SERVE;
        else self.bv_serve_style = BV_TOPSPIN_SERVE;
    }
    if (pulse == 34) BV_StartMatch(self);
    if (pulse == 30 || pulse == 35 || (pulse >= 31 && pulse <= 33)) BV_StopMatch();
    if (pulse == 30 || pulse == 35 || (pulse == 20 && !bv_match)) BV_ReadyServe(self);
    if (pulse >= 31 && pulse <= 33)
    {
        self.bv_mode = pulse - 30;
        if (self.bv_mode == 3)
        {
            setorigin(self, '-70 0 24');
            self.velocity = '0 0 0';
            self.bv_footing = 1;
            self.angles = '0 0 0';
            self.v_angle = '0 0 0';
            self.fixangle = TRUE;
        }
        BV_Feed(self, FALSE);
    }
    if (bv_change_at && self == bv_match_owner) { self.velocity = '0 0 0'; return; }
    if (pulse == 21 && !bv_match) BV_Feed(self, FALSE);
    self.bv_sidespin = BV_Clamp(self.bv_sidespin +
        (self.button5 - self.button4) * frametime * 1.6, -1, 1);

    blocking = BV_BlockInput(self);
    action = 0;
    if (self.button0 && !self.bv_previous_primary) action = 1;
    if (self.button3 && !self.bv_previous_secondary) action = 2;
    if (action && !blocking && !self.bv_preparing && time >= self.bv_recover_until)
        BV_BeginPreparation(self, action);
    if (self.bv_preparing)
    {
        self.bv_charge = BV_Charge(self);
        self.bv_timing = 0;
        if (self.bv_serve_contact) self.bv_timing = BV_ServeTiming(self);
        else if (BV_IsReceiving(self)) self.bv_timing = BV_ReceiveTiming(self);
        if (self.button8)
        {
            self.bv_aim = BV_Heading(self.v_angle_y);
            self.bv_last_pitch = self.v_angle_x;
            self.bv_read_direction = BV_ReadIncoming(self);
        }
        if ((self.bv_preparing == 1 && !self.button0) ||
            (self.bv_preparing == 2 && !self.button3))
            BV_Release(self);
    }
    self.bv_previous_primary = self.button0;
    self.bv_previous_secondary = self.button3;
    if (self.bv_armed_until > 0 && time > self.bv_armed_until)
    {
        self.bv_armed_until = 0;
        self.bv_serve_contact = 0;
        self.bv_receive_committed = FALSE;
        self.bv_aim_locked = 0;
        self.bv_message = "MISS - release when the ball is within reach";
        self.bv_last_result = BV_RESULT_MISS;
        self.bv_feedback_at = time;
    }

    if (self.button2 && !self.bv_previous_jump &&
        (self.flags & FL_ONGROUND) && self.bv_dive_until <= time)
    {
        self.velocity_z = BV_JumpSpeed();
        if (self.bv_serve_contact && self.bv_serve_style == BV_JUMP_FLOAT)
            self.velocity_z = 2 * BV_HOP_HEIGHT / BV_HopFlight();
        self.flags = self.flags - (self.flags & FL_ONGROUND);
        self.bv_takeoff_at = time;
        if (blocking) BV_BeginBlock(self);
    }
    self.bv_previous_jump = self.button2;
    if (self.button7 && !self.bv_previous_dive &&
        time >= self.bv_dive_ready && (self.flags & FL_ONGROUND))
    {
        heading = BV_Heading(self.v_angle_y);
        horizontal = self.velocity;
        horizontal_z = 0;
        if (vlen(horizontal) > 20) heading = normalize(horizontal);
        BV_SetDiveDirection(self, heading);
        self.velocity = heading * 250 + '0 0 55';
        self.flags = self.flags - (self.flags & FL_ONGROUND);
        self.bv_skid_at = 0;
        self.bv_dive_until = time + 0.48;
        self.bv_footing = 0;
        self.bv_dive_ready = time + 1.15;
    }
    self.bv_previous_dive = self.button7;
    BV_UpdateEyes(self);
    horizontal = self.velocity;
    horizontal_z = 0;
    speed = 185;
    if (self.bv_recover_until > time) speed = 135;
    if (self.bv_block_started && self.bv_blocking) speed = 65;
    if (self.bv_dive_until > time) speed = 250;
    if (self.bv_bump_slide && time - self.bv_last_contact < 0.55 && !self.bv_preparing &&
        self.bv_dive_until <= time && (self.flags & FL_ONGROUND))
    {
        horizontal = self.bv_slide_velocity * (1 - BV_Smooth((time - self.bv_last_contact) / 0.48));
        self.velocity_x = horizontal_x;
        self.velocity_y = horizontal_y;
    }
    if (self.bv_skid_at && self.bv_dive_until > time)
    {
        speed = vlen(self.bv_slide_velocity) * (1 - BV_Smooth((time - self.bv_skid_at) / 0.32));
        self.velocity = self.bv_dive_direction * speed;
        horizontal = self.velocity;
    }
    if (self.bv_slide_side && self.bv_dive_until > 0)
        speed = speed * BV_Clamp(fabs(time - self.bv_dive_until) / 0.22, 0, 1);
    if (vlen(horizontal) > speed)
    {
        horizontal = normalize(horizontal) * speed;
        self.velocity_x = horizontal_x;
        self.velocity_y = horizontal_y;
    }
    self.bv_state = bv_ball_state;
    self.bv_receiving = BV_IsReceiving(self);
};

void() PlayerPostThink =
{
    local vector position;
    if (!self.bv_isplayer) return;
    position = self.origin;
    position_x = BV_Clamp(position_x, -750, 750);
    position_y = BV_Clamp(position_y, -750, 750);
    if (bv_change_at && self == bv_match_owner) return;
    if (bv_match && self == bv_match_owner)
    {
        if (bv_ends_reversed) position_x = BV_Clamp(position_x, 20, 340);
        else position_x = BV_Clamp(position_x, -340, -20);
        position_y = BV_Clamp(position_y, -180, 180);
        if (self.bv_blocking && self.bv_block_started && !(self.flags & FL_ONGROUND))
            position_y = BV_Clamp(position_y, self.bv_block_lane - 6, self.bv_block_lane + 6);
    }
    if (position != self.origin) setorigin(self, position);
    self.bv_state = bv_ball_state;
    self.bv_feedback_age = BV_Clamp(time - self.bv_feedback_at, 0, 100);
    self.bv_feed_delay = 0;
    if (bv_feeder == self && bv_next_feed > time)
        self.bv_feed_delay = bv_next_feed - time;
    self.bv_in_reach = FALSE;
    BV_UpdateContactLatch(self, bv_ball.origin);
    if (bv_match && self.bv_action == 1 && (self.bv_preparing || self.bv_armed_until > time) &&
        self.bv_dive_until <= time && bv_touch_team == BV_Team(self) &&
        (bv_touches == 1 || bv_touches == 2) && fabs(bv_ball.origin_y) > 112 &&
        fabs(self.velocity_y) > 55 && !self.bv_rescue_frame)
    {
        self.bv_rescue_frame = BV_ChaseFrame(bv_touches,
            (bv_ball.origin - self.origin) * BV_Heading(self.v_angle_y + 90) > 0);
        if (bv_touches == 1 && bv_ball.origin_z > self.origin_z + 44 &&
            vlen(bv_ball.origin - self.origin) < 68)
        {
            if (self.bv_rescue_frame == BV_ANIM_SAVE_L) self.bv_rescue_frame = BV_ANIM_HIGH_SAVE_L;
            else self.bv_rescue_frame = BV_ANIM_HIGH_SAVE_R;
        }
    }
    if (BV_HighSave(self) && (self.bv_preparing || self.bv_armed_until > time) &&
        bv_touches == 1 && bv_ball.origin_z < self.origin_z + 38 && bv_ball.velocity_z < 0)
        self.bv_rescue_frame = BV_ChaseFrame(1, self.bv_rescue_frame == BV_ANIM_HIGH_SAVE_L);
    if (bv_ball_state == BV_LIVE &&
        !self.bv_contact_latched &&
        (self.bv_preparing || self.bv_armed_until > time) &&
        time - self.bv_last_contact > 0.22 && time >= self.bv_recover_until &&
        BV_MatchEligible(self, bv_ball.origin))
    {
        BV_ContactZone(self, bv_ball.origin);
        if (self.bv_assisted && self.bv_preparing && !BV_ReachFrame(self)) bv_hand_radius = bv_hand_radius * 0.45;
        self.bv_in_reach = BV_Reachable(self, bv_ball.origin);
    }
    BV_UpdatePreview(self);
    BV_Animate(self);
    BV_TreadSand(self);
    if (cvar("bv_playtest")) BV_PlayTestObserve();
    if (cvar("bv_matchtest")) BV_MatchTestObserve();
    if (cvar("bv_bottest")) BV_BotTestObserve();
    if (cvar("bv_blocktest")) BV_BlockTestObserve();
    if (cvar("bv_receivetest")) BV_ReceiveTestObserve();
    if (cvar("bv_netview")) BV_NetVisualObserve();
    if (cvar("bv_handview")) BV_HandVisualObserve();
    if (cvar("bv_modelview")) BV_ModelVisualObserve();
};

// Cancel preparation before the client releases held controls. Releasing a
// charged shot on entry would otherwise commit an accidental court contact.
void(float enabled) CSEv_BeachMenu_f =
{
    if (!self.bv_isplayer || self.bv_isbot) return;
    if (enabled && !self.bv_menu_active)
    {
        self.bv_menu_view_angles = self.v_angle;
        self.bv_menu_view_started = time;
        self.weaponmodel = "";
    }
    if (!enabled && self.bv_menu_active)
    {
        self.v_angle = self.bv_menu_view_angles;
        self.fixangle = TRUE;
        self.bv_menu_active = FALSE;
        BV_EquipAthlete(self);
    }
    self.bv_menu_active = enabled != 0;
    if (!enabled) return;
    BV_ResetBlock(self);
    self.bv_preparing = 0;
    self.bv_armed_until = 0;
    self.bv_aim_locked = FALSE;
    self.bv_serve_contact = FALSE;
    self.bv_receive_committed = FALSE;
    self.bv_charge = 0;
    self.bv_timing = 0;
    self.bv_previous_primary = self.bv_previous_secondary = 0;
};

// Menu preferences are explicit values, so several changes in one frame
// cannot overwrite one another in Quake's single impulse slot.
void(float option, float value) CSEv_BeachOption_ff =
{
    if (!self.bv_isplayer || self.bv_isbot) return;
    if (option == 0) self.bv_assisted = value != 0;
    if (option == 1) self.bv_overlays = value != 0;
};

void() PutClientInServer =
{
    self.classname = "player";
    self.bv_isplayer = TRUE;
    self.bv_menu_active = FALSE;
    BV_ResetBlock(self);
    self.health = 100;
    self.max_health = 100;
    self.takedamage = 0;
    self.deadflag = 0;
    self.movetype = MOVETYPE_WALK;
    self.solid = SOLID_BBOX;
    self.flags = 8;
    self.view_ofs = '0 0 27';
    BV_ResetAnimation(self);
    self.weapon = 0;
    self.items = 0;
    self.bv_arc = 0.35;
    self.bv_topspin = 0.35;
    self.bv_serve_style = BV_FLOAT_SERVE;
    self.bv_contact_side = -1;
    self.bv_last_contact = -1;
    self.bv_footing = 1;
    self.bv_assisted = FALSE;
    self.bv_overlays = FALSE;
    self.bv_message = "R SERVE | T FEED | 1-4 DRILLS | H HELP";
    BV_EquipAthlete(self);
    setorigin(self, '-288 0 24');
    self.angles = '0 0 0';
    self.v_angle = '0 0 0';
    self.fixangle = TRUE;
    self.bv_marker = spawn();
    self.bv_marker.movetype = MOVETYPE_NONE;
    self.bv_marker.solid = SOLID_NOT;
    setmodel(self.bv_marker, "progs/bv_marker.mdl");
    self.bv_marker.modelindex = 0;
    if (bv_ball_state == BV_IDLE) BV_ReadyServe(self);
    /* Compact screenshot fixture exercises the widest spin labels and help. */
    if (cvar("bv_visualtest") == 2)
    {
        self.bv_arc = 1;
        self.bv_sidespin = -1;
        self.bv_topspin = -1;
    }
    if (cvar("bv_netview")) BV_NetVisualSetup(self);
    if (cvar("bv_handview")) BV_HandVisualSetup(self);
    if (cvar("bv_modelview")) BV_ModelVisualSetup(self);
};

void() ClientConnect = {};
void() ClientKill =
{
    if (bv_match && self == bv_match_owner) BV_StartMatch(self);
    else if (!bv_match) BV_ReadyServe(self);
};
void() ClientDisconnect =
{
    if (self == bv_match_owner) BV_StopMatch();
    if (self == bv_display_actor) BV_EndContactDisplay();
    self.bv_isplayer = FALSE;
    if (self.bv_marker != world) remove(self.bv_marker);
    if (bv_holder == self) bv_holder = world;
    if (bv_last_player == self) bv_last_player = world;
    if (bv_feeder == self)
    {
        bv_feeder = world;
        bv_next_feed = 0;
        bv_ball_state = BV_IDLE;
    }
};
void() SetNewParms = {};
void() SetChangeParms = {};
