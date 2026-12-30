// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
.float bv_isplayer, bv_left_handed;
var float autocvar_bv_left_handed = 0;
var float autocvar_bv_left_bot = 0;
.float bv_menu_active;
.vector bv_menu_view_angles;
.float bv_menu_view_started;
.float bv_arc, bv_sidespin, bv_topspin, bv_charge, bv_kind;
.float bv_preparing, bv_prepare_started, bv_armed_until, bv_last_contact;
.float bv_action, bv_serve_contact, bv_previous_primary, bv_previous_secondary;
.float bv_getup_at, bv_slide_side, bv_body_yaw, bv_covering;
.float bv_previous_jump, bv_previous_dive, bv_dive_until, bv_dive_ready;
.float bv_mode, bv_targets, bv_attempts, bv_quality, bv_state;
.float bv_last_speed, bv_aim_locked, bv_last_result, bv_last_pitch;
.float bv_preview_next;
.float bv_contact_side;
.float bv_preview_result, bv_preview_range, bv_preview_height;
.float bv_feedback_at, bv_feedback_age, bv_in_reach, bv_feed_delay;
.float bv_depth, bv_footing, bv_contact_note, bv_timing;
.vector bv_preview_landing;
.vector bv_aim;
.entity bv_marker;
.string bv_message;
.float button3, button4, button5, button6, button7, button8;
.float gravity;
.float bv_isbot, bv_assisted, bv_overlays, bv_recover_until, bv_recovery;
.float bv_plan_kind, bv_plan_next, bv_arrival_at, bv_jump_ready;
.vector bv_goal, bv_shot_target;
.float bv_shot_apex;
.float bv_match_hint;
.float bv_contact_latched, bv_latch_radius;
.vector bv_latch_offset, bv_dive_direction;
.float bv_serve_style, bv_float_seed, bv_receive_contact, bv_receiving;
.float bv_receive_committed, bv_release_timing, bv_release_error;
.vector bv_read_direction;
.float bv_anim_clip, bv_anim_started, bv_anim_next, bv_anim_phase;
.float bv_anim_air, bv_anim_air_started;
.float bv_anim_cut;
// The approach had already swung the arms up when the feet left the sand.
.float bv_anim_swept;                     // Share of takeoff already spent on the sand.
.float bv_swing_phase, bv_swing_lag, bv_swing_hit;
// How the ball is met, and when the pass or set being finished was struck.
.float bv_rescue_frame, bv_yield_at, bv_low_until;
.vector bv_runout, bv_strike_drift;
.float bv_brace_side, bv_brake_at, bv_brake_side, bv_signal_until;
.float bv_chase_bump, bv_open_side;
.float bv_early_swing, bv_wide_receive, bv_step_set, bv_running_bump, bv_bump_lane;
.float bv_skid_at, bv_redirect, bv_step_set_until;
.float bv_flinch_at, bv_flinch_frame, bv_spill, bv_replant_at, bv_scramble_until;
.float bv_challenge, bv_counterpress, bv_flying, bv_bump_slide, bv_fall;
.float bv_wide_land, bv_hedge, bv_open_until, bv_transition;
.float bv_joust_at, bv_give_delay, bv_first_block;
float(entity player) BV_HardDrive;
float(vector start, vector finish) BV_TryJoust;
.vector bv_slide_velocity;
.float bv_pass_lane, bv_finish_started, bv_folding;
.float bv_knee_pop, bv_set_drift;
.float bv_scissor, bv_block_step, bv_pancake, bv_overhead_at;
.vector bv_swing_aim;
.float bv_fold_clip, bv_split_until, bv_on_two;
.float bv_block_jump_at, bv_peel_until, bv_cross_until;
.float bv_blocking, bv_block_started, bv_block_contacted, bv_takeoff_at;
.vector bv_block_normal;
.float bv_block_lane, bv_defense_role;
.float bv_read_at, bv_pursuit_until, bv_recoil;
.float bv_cover_at, bv_seam_frame, bv_scoot;

entity bv_seam_owner, bv_home_receiver, bv_away_receiver;
float bv_seam_until;
entity bv_match_owner, bv_partner, bv_opponent1, bv_opponent2, bv_server;
float bv_match, bv_home_score, bv_away_score, bv_match_phase;
// Team signs are physical court ends. Scoreboard signs stay with the shirts.
float bv_ends_reversed, bv_change_at, bv_score_server, bv_score_touch;
.vector bv_change_start;
float bv_serving_team, bv_touch_team, bv_touches, bv_serve_pending;
float bv_match_next, bv_match_goal;
float bv_point_reason;
float bv_touch_was_block;
entity bv_touch_actor;
vector bv_partner_position, bv_opponent1_position, bv_opponent2_position;
entity bv_shadow;

void(entity player) BV_StartMatch;
void() BV_StopMatch;
void(vector position) BV_MatchLanding;
float(entity player, vector point) BV_MatchEligible;
float(entity player) BV_MatchContact;
float(entity player) BV_Team;
void(entity player, vector contact) BV_BotBuildShot;
void() BV_UpdateMatch;
void(entity player) BV_Animate;
void(entity player) BV_TreadSand;
void(entity player) BV_ResetAnimation;
void(entity player) BV_RunAnimationTests;
void() BV_MatchTestInput;
void() BV_MatchTestObserve;
void(entity player) BV_ResetBlock;
float(entity player) BV_BlockInput;
float(vector start, vector finish) BV_FindBlock;
void(vector incoming) BV_BlockContact;
entity bv_block_actor, bv_serve_blocker;
vector bv_block_point;
void() BV_BlockTestInput;
void() BV_BlockTestObserve;

entity bv_ball, bv_holder, bv_last_player, bv_feeder;
vector bv_ball_spin;
float bv_ball_state, bv_accumulator, bv_next_feed, bv_net_touched, bv_under_net;
float bv_antenna_touched;
float bv_live_time;
vector bv_toss_lift, bv_toss_drift;
float bv_toss_drift_end, bv_toss_end, bv_toss_height;
entity bv_toss_actor;
float(float value) BV_Smooth;
// Change hands between plays. Body and camera use identical frame numbers.
void(entity actor) BV_EquipAthlete =
{
    local float left;
    left = autocvar_bv_left_handed != 0;
    if (actor.bv_isbot) left = autocvar_bv_left_bot > 0 && actor.skin == autocvar_bv_left_bot;
    actor.bv_left_handed = left;
    if (left) setmodel(actor, "progs/bv_athlete_left.iqm");
    else setmodel(actor, "progs/bv_athlete.iqm");
    if (actor.bv_isbot) setsize(actor, '-14 -14 -24', '14 14 32');
    else
    {
        setsize(actor, '-16 -16 -24', '16 16 32');
        if (!actor.bv_menu_active)
        {
            if (left) actor.weaponmodel = "progs/bv_hands_left.iqm";
            else actor.weaponmodel = "progs/bv_hands.iqm";
        }
    }
};

float(entity player) BV_HandSign =
{
    return 1 - 2 * player.bv_left_handed;
};

vector(entity player) BV_CarryPoint =
{
    return player.origin + BV_Heading(player.v_angle_y) * BV_CARRY_FORWARD + '0 0 1' * BV_CARRY_HEIGHT;
};
float bv_ball_float, bv_ball_phase;
vector bv_ball_position;
// Only a floor impact starts this cosmetic motion. The live ball velocity,
// result and landing marker stay frozen after the whistle.
vector bv_sand_velocity, bv_sand_impact;

void(entity player, vector contact) BV_Contact;
void(entity player, float automatic) BV_Feed;
float(entity player) BV_Charge;
float(entity player) BV_ServeTiming;
float(entity player) BV_IsReceiving;
void(vector point, vector incoming) BV_NetImpact;

float(vector position) BV_InCourt =
{
    return fabs(position_x) <= BV_HALF_LENGTH + BV_RADIUS &&
           fabs(position_y) <= BV_HALF_WIDTH + BV_RADIUS;
};

/* Six practice zones per side, shown on the overhead HUD. Keep these bounds
 * matched to BV_MapTargets so placement scoring has a visible reference.
 */
float(vector position) BV_OnTarget =
{
    local float x, y;
    x = fabs(position_x);
    y = fabs(position_y);
    return (fabs(x - 80) <= 28 || fabs(x - 208) <= 28) &&
           (y <= 26 || fabs(y - 92) <= 26);
};

float(vector position, float side, float net, float under) BV_LandingResult =
{
    if (under) return BV_RESULT_UNDER;
    if (!BV_InCourt(position)) return BV_RESULT_OUT;
    if (position_x * side >= 0)
    {
        if (net) return BV_RESULT_NET;
        return BV_RESULT_OWN;
    }
    if (BV_OnTarget(position)) return BV_RESULT_TARGET;
    return BV_RESULT_IN;
};

float(vector position, float side, float net, float under, float antenna,
      float duration) BV_AttemptResult =
{
    if (antenna) return BV_RESULT_ANTENNA;
    /* Expiring in midair is a miss, even above an opponent target. Keep
     * this classification shared by live scoring and the training preview.
     */
    if (duration >= BV_MAX_FLIGHT && !under)
    {
        if (net) return BV_RESULT_NET;
        return BV_RESULT_OUT;
    }
    return BV_LandingResult(position, side, net, under);
};

void(vector position) BV_DentSand;
void() BV_EndContactDisplay;
void(vector position) BV_FinishRally =
{
    BV_EndContactDisplay();
    if (position_z <= BV_RADIUS + 0.1 && vlen(bv_ball.velocity) > 60)
    {
        BV_DentSand(position);
        sound(bv_ball, 2, "beach/sand.wav", BV_Clamp(vlen(bv_ball.velocity) / 700, 0.25, 0.8), 1);
    }
    bv_ball_state = BV_DEAD;
    bv_ball.velocity = '0 0 0';
    bv_ball_spin = '0 0 0';
    bv_ball_float = 0;
    setorigin(bv_ball, position);
    if (bv_match)
    {
        BV_MatchLanding(position);
        return;
    }
    if (bv_last_player != world)
    {
        bv_last_player.bv_attempts = bv_last_player.bv_attempts + 1;
        bv_last_player.bv_feedback_at = time;
        bv_last_player.bv_last_result = BV_AttemptResult(position,
            bv_last_player.bv_contact_side, bv_net_touched, bv_under_net,
            bv_antenna_touched, bv_live_time);
        if (bv_last_player.bv_last_result == BV_RESULT_ANTENNA)
        {
            bv_last_player.bv_message = "ANTENNA - keep the ball inside the rods";
        }
        else if (bv_last_player.bv_last_result == BV_RESULT_UNDER)
        {
            bv_last_player.bv_message = "UNDER NET";
        }
        else if (bv_last_player.bv_last_result == BV_RESULT_OUT)
        {
            bv_last_player.bv_message = "OUT - reduce power or change arc";
        }
        else if (bv_last_player.bv_last_result == BV_RESULT_OWN ||
                 bv_last_player.bv_last_result == BV_RESULT_NET)
        {
            if (bv_net_touched)
                bv_last_player.bv_message = "NET - give the ball more clearance";
            else
                bv_last_player.bv_message = "OWN COURT - prepare the next contact";
        }
        else if (bv_last_player.bv_last_result == BV_RESULT_TARGET)
        {
            bv_last_player.bv_targets = bv_last_player.bv_targets + 1;
            bv_last_player.bv_message = "TARGET HIT";
            sound(bv_ball, 1, "beach/target.wav", 0.7, 1);
        }
        else
        {
            bv_last_player.bv_message = "IN - try placing the next shot on a target";
        }
    }
    if (bv_feeder != world && bv_feeder.bv_mode > 0)
        bv_next_feed = time + 1.35;
};

vector bv_hand_position;
float bv_hand_radius;

// The middle of the airborne hitting zone: the ball in front of a hand that is
// itself over the shoulder. Other strokes reach 17 units ahead.
const float BV_STRIKE_REACH = 6;
vector(float frame, float view) BV_ReboundPoint;
float(entity player) BV_DiveFrame =
{
    if (player.bv_flying) return player.bv_flying;
    if (player.bv_slide_side > 0) return BV_ANIM_SLIDE_L + 6;
    if (player.bv_slide_side < 0) return BV_ANIM_SLIDE_R + 6;
    if (player.bv_pancake) return BV_ANIM_PANCAKE + 2;
    return BV_ANIM_DIVE + 8;
};

// The outside hand leads on two. On three turn the platform infield.
// Keep the side through the last step, even when the runner brakes.
float(entity player) BV_HighSave =
{
    return player.bv_rescue_frame == BV_ANIM_HIGH_SAVE_L || player.bv_rescue_frame == BV_ANIM_HIGH_SAVE_R;
};

float(entity player) BV_ThirdRunout =
{
    return player.bv_rescue_frame == BV_ANIM_RUNOUT_L || player.bv_rescue_frame == BV_ANIM_RUNOUT_R;
};

float(entity player) BV_RunoutDuration =
{
    if (BV_ThirdRunout(player)) return 0.48;
    if (BV_HighSave(player)) return 0.42;
    return 0.25;
};

float(float touches, float left) BV_ChaseFrame =
{
    if (touches == 1)
    {
        if (left) return BV_ANIM_SAVE_L;
        return BV_ANIM_SAVE_R;
    }
    if (left) return BV_ANIM_RUNOUT_L;
    return BV_ANIM_RUNOUT_R;
};

// Predict the height at the front of the platform. A falling drive
// can be chest high now and still reach the low dig by the time it arrives.
float(entity player) BV_HighPlatform =
{
    local vector delta, forward, incoming;
    local float speed, arrival, lateral, yaw;
    if (player.bv_action != 1 || !(player.flags & FL_ONGROUND) || player.bv_serve_contact ||
        player.bv_rescue_frame || player.bv_dive_until > time || bv_ball_state != BV_LIVE) return 0;
    delta = bv_ball.origin - player.origin;
    incoming = bv_ball.velocity - player.velocity;
    if (!BV_HardDrive(player))
    {
        if (!player.bv_isbot && bv_match && bv_touch_team == BV_Team(player) && bv_touches == 1 &&
            bv_touch_actor != player && !bv_touch_was_block && vlen(player.velocity) < 45 &&
            delta_z >= 23 && delta_z < 41 && incoming_z < 0 &&
            fabs(delta * BV_Heading(player.v_angle_y + 90)) < 8)
            return BV_ANIM_CHEST_BUMP;
        if (!player.bv_isbot && bv_match && bv_touch_team == BV_Team(player) && bv_touches == 1 &&
            bv_touch_actor != player && !bv_touch_was_block && vlen(player.velocity) < 45 &&
            delta_z >= 12 && delta_z < 23 && incoming_z < 0 &&
            fabs(delta * BV_Heading(player.v_angle_y) - 20.27) < 4 &&
            fabs(delta * BV_Heading(player.v_angle_y + 90)) < 4)
            return BV_ANIM_DOUBLE_KNEE;
        return 0;
    }
    yaw = player.v_angle_y;
    if (player.bv_isbot) yaw = player.angles_y;
    forward = BV_Heading(yaw);
    speed = -(incoming * forward);
    if (speed < 150 || delta * forward < 6) return 0;
    arrival = BV_Clamp((delta * forward - 14) / speed, 0, 0.25);
    delta = delta + incoming * arrival;
    delta_z = delta_z - 0.5 * BV_Clamp(autocvar_bv_gravity, 100, 800) * arrival * arrival;
    lateral = delta * BV_Heading(yaw + 90);
    if (delta_z < 22 || delta_z > 33 || fabs(lateral) < 2 || fabs(lateral) > 17) return 0;
    if (lateral > 0) return BV_ANIM_TWIST_L;
    return BV_ANIM_TWIST_R;
};

float(entity player) BV_ReachFrame =
{
    if (player.bv_dive_until > time) return BV_DiveFrame(player);
    if (player.bv_action != 1 || (!player.bv_preparing && player.bv_armed_until <= time)) return 0;
    if (player.bv_overhead_at > 0 && time < player.bv_overhead_at + 0.3)
        return BV_ANIM_OVERHEAD_DIG + 2;
    if (player.bv_rescue_frame) return player.bv_rescue_frame;
    return BV_HighPlatform(player);
};

void(entity player, vector ball) BV_ContactZone =
{
    local float height, forward, pose, yaw;
    local vector offset;
    pose = BV_ReachFrame(player);
    if (pose)
    {
        yaw = player.v_angle_y;
        if (player.bv_isbot) yaw = player.angles_y;
        offset = BV_ReboundPoint(pose, FALSE);
        if (pose == BV_ANIM_PANCAKE + 2) offset_y = offset_y * BV_HandSign(player);
        // The fitted point is the center of a resting ball. Sweep against
        // the tissue immediately beneath it, including the ball radius.
        bv_hand_radius = BV_RADIUS + 1;
        bv_hand_position = player.origin + BV_Heading(yaw) * offset_x +
            BV_Heading(yaw + 90) * offset_y + '0 0 1' * (offset_z - bv_hand_radius);
        if (pose == BV_ANIM_TWIST_L || pose == BV_ANIM_TWIST_R)
            bv_hand_position = bv_hand_position + ('0 0 1' - BV_Heading(yaw)) * bv_hand_radius;
        if (pose == BV_ANIM_OVERHEAD_DIG + 2)
            bv_hand_position = bv_hand_position + ('0 0 1' - BV_Heading(yaw)) * bv_hand_radius;
        return;
    }
    height = 20;
    forward = 17;
    bv_hand_radius = 25 + BV_RADIUS;
    if (player.bv_action == 2)
    {
        height = 45;
        if (player.bv_isbot && player.bv_plan_kind == BV_SET && !player.bv_on_two)
        {
            // Aim under the open fingers. The assisted sweep includes
            // half a ball of tolerance beyond the width of the hands.
            forward = 8.5;
            height = 38;
            bv_hand_radius = 13;
        }
    }
    if (player.bv_action == 1 && !BV_IsReceiving(player) && ball_z > player.origin_z + 36 &&
        (!bv_match || player.bv_match_hint != BV_HINT_RECEIVE) &&
        (!player.bv_isbot || player.bv_plan_kind != BV_PASS))
    {
        height = 53;
        if (!(player.flags & FL_ONGROUND)) forward = BV_STRIKE_REACH;
        bv_hand_radius = 30 + BV_RADIUS;
    }
    if (player.bv_serve_contact)
    {
        // Serve reach at the standing or airborne strike.
        if (player.bv_serve_style != BV_TOPSPIN_SERVE)
        {
            offset = BV_ReboundPoint(BV_ANIM_FLOAT_SERVE, FALSE);
            offset_y = offset_y * BV_HandSign(player);
            bv_hand_position = player.origin + BV_Heading(player.v_angle_y) * offset_x +
                BV_Heading(player.v_angle_y + 90) * offset_y + '0 0 1' * offset_z;
            bv_hand_radius = 23 + BV_RADIUS;
            return;
        }
        height = 71;
        if (player.bv_serve_style == BV_TOPSPIN_SERVE)
        {
            forward = 10;
            if (!(player.flags & FL_ONGROUND))
            {
                height = 53;
                forward = BV_STRIKE_REACH;
            }
        }
        bv_hand_radius = 23 + BV_RADIUS;
    }
    bv_hand_position = player.origin + BV_Heading(player.v_angle_y) * forward +
                       '0 0 1' * height;
};

/* A slow ball can remain in the hands after a recovery timer expires.
 * Release the latch only after separation from the original contact volume;
 * changing shot buttons or poses cannot manufacture a second touch.
 */
void(entity player, vector point) BV_UpdateContactLatch =
{
    if (player.bv_contact_latched &&
        vlen(point - player.origin - player.bv_latch_offset) > player.bv_latch_radius + 2)
        player.bv_contact_latched = FALSE;
};

void() BV_ClearContactLatches =
{
    local entity player;
    player = find(world, classname, "player");
    while (player != world)
    {
        player.bv_contact_latched = FALSE;
        player = find(player, classname, "player");
    }
};

/* The timing cue and actual contact share both reach and obstruction checks. */
float(entity player, vector point) BV_Reachable =
{
    if (player.bv_dive_until > time &&
        (player.bv_dive_until - time > 0.28 || player.bv_dive_until - time < 0.05)) return FALSE;
    if (vlen(point - bv_hand_position) > bv_hand_radius) return FALSE;
    traceline(bv_hand_position, point, TRUE, player);
    if (trace_fraction != 1) return FALSE;
    if (bv_hand_position_x * point_x < 0 &&
        fabs(point_y) < BV_NET_HALF_LENGTH &&
        point_z < BV_NET_HEIGHT + BV_RADIUS) return FALSE;
    // The visible equipment has no BSP hull for balls or hands. Use the same
    // swept volumes so the cue, manual release and assisted hits cannot reach
    // through padding, net wings or rods.
    return !BV_EquipmentSweepRadius(bv_hand_position, point, 0);
};

// A broad preparation/grade zone is useful for timing, but must not hit
// a falling set before it reaches the striking palm. The arm meets the ball at
// eleven o'clock seen from the side, so the hand is above the shoulder rather
// than out in front. These two spheres were fitted to the exported strike.
const float BV_PALM_FORWARD = 2.1;
const float BV_PALM_RIGHT = 4.7;
const float BV_PALM_HEIGHT = 54.75;
const float BV_PALM_RADIUS = 1.6;
const float BV_TIP_HEIGHT = 3.5;
const float BV_TIP_BACK = 0.9;
const float BV_TIP_RADIUS = 0.75;
// Line up the set in front of the striking shoulder on either court.
vector(entity player, float yaw) BV_StrikeOffset =
{
    return BV_Heading(yaw) * BV_PALM_FORWARD +
        BV_Heading(yaw - 90) * (BV_PALM_RIGHT * BV_HandSign(player));
};

vector(entity player) BV_StrikePalm =
{
    local float yaw;
    yaw = player.v_angle_y;
    if (player.bv_isbot) yaw = player.angles_y;
    return player.origin + BV_StrikeOffset(player, yaw) + '0 0 1' * BV_PALM_HEIGHT;
};

float(entity player) BV_IsJumpAttack =
{
    if (player.bv_serve_contact || player.bv_action != 1 || player.bv_dive_until > time ||
        BV_IsReceiving(player)) return FALSE;
    if (player.bv_isbot) return player.bv_plan_kind == BV_SPIKE;
    return !(player.flags & FL_ONGROUND) && bv_ball.origin_z > player.origin_z + 36;
};

// Solve the first surface crossing along the unobstructed part of the step.
// Relative motion accounts for the player's rise. A miss returns -1.
float(vector offset, vector travel, float radius) BV_HandEntry =
{
    local float speed2, approach, separation, disc, entry;
    separation = offset * offset - radius * radius;
    if (separation <= 0) return 0;
    speed2 = travel * travel;
    approach = -(offset * travel);
    disc = approach * approach - speed2 * separation;
    if (speed2 < 0.000001 || approach <= 0 || disc < 0) return -1;
    entry = (approach - sqrt(disc)) / speed2;
    if (entry > 1) return -1;
    return entry;
};

float(entity player, vector start, vector finish) BV_PalmSweep =
{
    local vector offset, travel;
    local float palm, tips, yaw;
    local vector across;
    yaw = player.v_angle_y;
    if (player.bv_isbot) yaw = player.angles_y;
    offset = start - BV_StrikePalm(player);
    travel = finish - start;
    travel = travel - player.velocity * BV_Clamp(vlen(travel) / BV_Clamp(vlen(bv_ball.velocity), 1, 2000), 0, BV_STEP);
    // A manual release can catch the edge of the palm. Widen only across
    // the hand so a ball still in front of the fingers cannot rebound early.
    if (!player.bv_preparing)
    {
        across = BV_Heading(yaw + 90);
        offset = offset - across * BV_Clamp(offset * across, -1, 1);
    }
    palm = BV_HandEntry(offset, travel, BV_RADIUS + BV_PALM_RADIUS);
    tips = BV_HandEntry(offset - '0 0 1' * BV_TIP_HEIGHT + BV_Heading(yaw) * BV_TIP_BACK, travel, BV_RADIUS + BV_TIP_RADIUS);
    if (tips >= 0 && (palm < 0 || tips < palm)) return tips;
    return palm;
};

/* Release arms a short contact window. A fast ball crossing the hands
 * between frames can still be hit, but cannot be hit across the court.
 */
float(vector start, vector finish) BV_TryContacts =
{
    local entity player;
    local vector closest;
    local float ready, radius, entry, platform;
    player = find(world, classname, "player");
    while (player != world)
    {
        BV_UpdateContactLatch(player, start);
        ready = FALSE;
        if (player.bv_armed_until >= time && player.bv_armed_until > 0)
            ready = TRUE;
        if (player.bv_assisted && player.bv_preparing &&
            time - player.bv_prepare_started >= 0.12)
            ready = TRUE;
        if (player.bv_isbot && player.bv_plan_kind == BV_SET && !player.bv_on_two &&
            !player.bv_serve_contact && (bv_ball.velocity_z > 0 || player.bv_arrival_at > time + 0.12))
            ready = FALSE;
        if (player.bv_serve_contact && player.bv_preparing &&
            BV_ServeTiming(player) < 0.92) ready = FALSE;
        if (player.bv_overhead_at > 0 && time < player.bv_overhead_at + 0.3 &&
            fabs(time - player.bv_overhead_at) > 0.09) ready = FALSE;
        if (player.bv_pancake && player.bv_dive_until > time &&
            (player.bv_dive_until - time > 0.32 || player.bv_dive_until - time < 0.1)) ready = FALSE;
        // The high toss also passes the contact zone on its way up.
        if (player.bv_serve_contact && player.bv_serve_style != BV_FLOAT_SERVE &&
            bv_live_time < bv_toss_end - 0.015) ready = FALSE;
        if (player.bv_isplayer && ready && !player.bv_contact_latched &&
            time >= player.bv_recover_until &&
            time - player.bv_last_contact > 0.22)
        {
            BV_ContactZone(player, start);
            entry = 0;
            platform = BV_ReachFrame(player);
            if (platform)
            {
                entry = BV_HandEntry(start - bv_hand_position, finish - start, bv_hand_radius);
                closest = start + (finish - start) * entry;
                bv_hand_radius = bv_hand_radius + 0.001;
                // A high ball that slips by still draws a shoulder turn.
                if ((platform == BV_ANIM_TWIST_L || platform == BV_ANIM_TWIST_R) &&
                    entry < 0 && vlen(start - bv_hand_position) < 12 &&
                    (start - bv_hand_position) * (finish - start) >= 0 &&
                    time >= player.bv_flinch_at + 0.4)
                {
                    player.bv_flinch_at = time;
                    player.bv_flinch_frame = platform;
                }
            }
            else if (BV_IsJumpAttack(player))
            {
                entry = BV_PalmSweep(player, start, finish);
                closest = start + (finish - start) * entry;
            }
            else closest = BV_ClosestPoint(start, finish, bv_hand_position);
            radius = bv_hand_radius;
            if (player.bv_preparing && !BV_ReachFrame(player)) bv_hand_radius = radius * 0.45;
            if (entry >= 0 && BV_Reachable(player, closest) && BV_MatchEligible(player, closest))
            {
                if (player.bv_preparing) player.bv_charge = BV_Charge(player);
                BV_Contact(player, closest);
                return TRUE;
            }
        }
        player = find(player, classname, "player");
    }
    return FALSE;
};

// The palm carries the ball through the first 100 ms client blend.
// Finish the lift before the apex, even under higher practice gravity.
float(float age) BV_TossLiftFraction =
{
    local float end, t;
    end = BV_Clamp(130 / BV_Clamp(autocvar_bv_gravity, 100, 800), 0.16, 0.26);
    if (age <= 0.1) return 1.7 * age;
    t = BV_Clamp((age - 0.1) / (end - 0.1), 0, 1);
    // Hermite interpolation matches lift velocity at release and ends at zero.
    return 0.17 + 0.83 * BV_Smooth(t) + 1.7 * (end - 0.1) * t * (1 - t) * (1 - t);
};

// A jump toss goes up in front of the server, who runs in under it. Once the
// palm lets go, the ball works back to the hitting shoulder by the swing.
float(float age) BV_TossDriftFraction =
{
    return BV_Smooth((age - 0.1) / (bv_toss_drift_end - 0.1));
};

void(float dt) BV_BallStep =
{
    local vector old, position, launch_velocity, spin, impact, normal;
    local float fraction, event, remaining, gravity;
    if (bv_ball_state != BV_LIVE) return;
    bv_live_time = bv_live_time + dt;
    if (bv_live_time > BV_MAX_FLIGHT)
    {
        /* A ball balanced on the tape must not stall an automatic drill. */
        BV_FinishRally(bv_ball.origin);
        return;
    }
    // A two-hand counterpress yields toward the blocker, then extends.
    // The exit velocity is chosen once. Keep other touches out of this
    // short shared interval and advance it on the fixed physics clock.
    if (bv_last_player != world && bv_last_player.bv_counterpress &&
        bv_last_player.bv_kind == BV_BLOCK && bv_live_time <= 0.12)
    {
        fraction = bv_live_time / 0.12;
        position = bv_last_player.origin + bv_last_player.bv_latch_offset;
        position_x = position_x + BV_Team(bv_last_player) * 2 * sin(BV_PI * fraction);
        position_z = position_z - 1.5 * sin(BV_PI * fraction);
        if (position_z > BV_NET_HEIGHT + BV_RADIUS)
        {
            setorigin(bv_ball, position);
            return;
        }
    }
    old = bv_ball.origin;
    BV_IntegrateFlight(old, bv_ball.velocity, bv_ball_spin, dt, bv_ball_float, bv_ball_phase);
    bv_ball_phase = bv_step_phase;
    position = bv_step_position;
    // Blend the guide hand into the toss, retaining wind and spin.
    if (bv_toss_actor != world && !bv_toss_actor.bv_serve_contact) bv_toss_actor = world;
    if (bv_toss_actor != world)
    {
        position = position + bv_toss_lift * (BV_TossLiftFraction(bv_live_time) -
            BV_TossLiftFraction(bv_live_time - dt));
        fraction = BV_TossDriftFraction(bv_live_time);
        position = position + bv_toss_drift * (fraction -
            BV_TossDriftFraction(bv_live_time - dt));
        if (bv_toss_actor.bv_serve_style != BV_TOPSPIN_SERVE)
        {
            // The height left to climb on a parabola scales with time
            // remaining squared. Fit the release to the standing palm at
            // any practice gravity without a mid-toss drop or a new clock.
            if (bv_live_time > 0.1001)
            {
                fraction = BV_Clamp(bv_toss_end - bv_live_time, 0, 2);
                fraction = fraction / (fraction + dt);
                position_z = bv_toss_height + (old_z - bv_toss_height) * fraction * fraction;
            }
            if (bv_live_time >= bv_toss_end) bv_toss_actor = world;
        }
        else if (bv_live_time > 0.1001)
        {
            // Start at the actual release height. Solve the vertical parabola
            // through the striking palm at the scheduled descending crossing.
            // The horizontal integration still carries the server's momentum.
            gravity = BV_Clamp(autocvar_bv_gravity, 100, 800);
            remaining = bv_toss_end - bv_live_time + dt;
            bv_step_velocity_z = (bv_toss_height - old_z) / remaining + gravity * remaining * 0.5;
            position_z = old_z + (bv_step_velocity_z - gravity * dt * 0.5) * dt;
            bv_step_velocity_z = bv_step_velocity_z - gravity * dt;
            if (bv_live_time >= bv_toss_end) bv_toss_actor = world;
        }
    }
    launch_velocity = bv_step_velocity;
    spin = bv_step_spin;
    impact = position;
    fraction = 1;
    event = 0;
    normal = '0 0 0';
    if (position_z <= BV_RADIUS)
    {
        event = 1;
        fraction = 0;
        if (old_z != position_z)
            fraction = BV_Clamp((old_z - BV_RADIUS) / (old_z - position_z), 0, 1);
        impact = old + (position - old) * fraction;
        impact_z = BV_RADIUS;
    }
    if (BV_EquipmentSweep(old, position) && bv_equipment_fraction < fraction)
    {
        event = bv_equipment_kind;
        if (event == 1) event = 2;
        else if (event == 2) event = 4;
        else event = 5;
        fraction = bv_equipment_fraction;
        impact = bv_equipment_position;
        normal = bv_equipment_normal;
    }
    /* Point traces avoid Quake's fixed player-sized hulls. Include raised
     * horizontal surfaces as well as post sides; the sand event is earlier
     * than its point trace because it already accounts for the ball radius.
     */
    traceline(old, position, TRUE, bv_ball);
    if (!trace_startsolid && trace_fraction < fraction)
    {
        event = 3;
        impact = trace_endpos + trace_plane_normal * BV_RADIUS;
        normal = trace_plane_normal;
    }
    /* A hand contact before an obstacle consumes the shot without recording
     * a future net/floor event. Never search beyond the first obstacle.
     */
    if (BV_TryJoust(old, impact)) return;
    if (BV_FindBlock(old, impact))
    {
        if (BV_TryContacts(old, bv_block_point)) return;
        BV_BlockContact(launch_velocity);
        return;
    }
    if (BV_TryContacts(old, impact)) return;
    if (BV_UnderNetSweep(old, impact))
    {
        bv_under_net = TRUE;
        if (bv_match)
        {
            BV_FinishRally(impact);
            return;
        }
    }
    position = impact;
    if (event) BV_EndContactDisplay();
    if (event == 5)
    {
        bv_antenna_touched = TRUE;
        sound(bv_ball, 1, "beach/net.wav", 0.7, 1);
        BV_FinishRally(position);
        return;
    }
    if (event == 1)
    {
        bv_sand_impact = position;
        bv_sand_velocity = launch_velocity * 0.2;
        bv_sand_velocity_z = 0;
        if (vlen(bv_sand_velocity) > 100) bv_sand_velocity = normalize(bv_sand_velocity) * 100;
        bv_sand_velocity_z = BV_Clamp(-launch_velocity_z * 0.18, 0, 48);
        BV_FinishRally(position);
        return;
    }
    if (event == 2)
    {
        BV_NetImpact(position, launch_velocity);
        position = position + normal * 0.01;
        launch_velocity = BV_Reflect(launch_velocity, normal, 0.22, 0.65);
        spin = spin * 0.4;
        bv_ball_float = bv_ball_float * 0.4;
        bv_net_touched = TRUE;
        sound(bv_ball, 1, "beach/net.wav", 0.7, 1);
    }
    if (event == 3 || event == 4)
    {
        position = position + normal * 0.01;
        launch_velocity = BV_Reflect(launch_velocity, normal, 0.3, 1);
        spin = spin * 0.4;
        bv_ball_float = bv_ball_float * 0.4;
    }
    setorigin(bv_ball, position);
    bv_ball.velocity = launch_velocity;
    bv_ball_spin = spin;
    BV_AdvanceBallRotation(spin, dt);
    bv_ball.angles = bv_draw_angles;
    if (fabs(position_x) > 1100 || fabs(position_y) > 1100 || position_z > 1200)
        BV_FinishRally(position);
};

void(float dt) BV_SandStep =
{
    local vector position, horizontal;
    local float speed;
    if (bv_sand_velocity == '0 0 0') return;
    horizontal = bv_sand_velocity;
    horizontal_z = 0;
    position = bv_ball.origin + bv_sand_velocity * dt;
    bv_sand_velocity_z = bv_sand_velocity_z - BV_Clamp(autocvar_bv_gravity, 100, 800) * dt;
    if (position_z <= BV_RADIUS)
    {
        position_z = BV_RADIUS;
        speed = vlen(horizontal);
        bv_sand_velocity = normalize(horizontal) * BV_Clamp(speed - 140 * dt, 0, 100);
    }
    traceline(bv_ball.origin, position, TRUE, bv_ball);
    if (trace_startsolid || trace_fraction < 1 || BV_EquipmentSweep(bv_ball.origin, position))
    {
        bv_sand_velocity = '0 0 0';
        return;
    }
    setorigin(bv_ball, position);
    BV_AdvanceBallRotation(BV_Cross('0 0 1', horizontal) * (1 / BV_RADIUS), dt);
    bv_ball.angles = bv_draw_angles;
};

void() BV_DrawContact;
float bv_carry_start;
float() BV_GripTurn =
{
    local float age;
    age = time - bv_carry_start;
    age = age - floor(age / 1.6) * 1.6;
    // Roll the panels into the other palm, then settle before the toss.
    return BV_Smooth((age - 0.12) / 0.2) - 2 * BV_Smooth((age - 0.42) / 0.30)
        + BV_Smooth((age - 0.85) / 0.22);
};

void() BV_UpdateBall =
{
    if (bv_ball_state == BV_HELD && bv_holder != world)
    {
        setorigin(bv_ball, BV_CarryPoint(bv_holder));
        BV_ResetBallRotation();
        BV_AdvanceBallRotation(BV_Heading(bv_holder.v_angle_y), BV_GripTurn() * BV_HandSign(bv_holder) * 42 * BV_PI / 180);
        bv_ball.angles = bv_draw_angles;
    }
    /* Retain fractional time, so changing rendering/server frame rates does
     * not change the ball flight. Cap backlog after a pause.
     */
    bv_accumulator = bv_accumulator + BV_Clamp(frametime, 0, 0.25);
    while (bv_accumulator >= BV_STEP)
    {
        if (bv_ball_state == BV_DEAD) BV_SandStep(BV_STEP);
        else BV_BallStep(BV_STEP);
        bv_accumulator = bv_accumulator - BV_STEP;
    }
    if (bv_next_feed > 0 && time >= bv_next_feed && bv_feeder != world)
    {
        bv_next_feed = 0;
        BV_Feed(bv_feeder, TRUE);
    }
    bv_ball_position = bv_ball.origin;
    BV_DrawContact();
    if (bv_ball_state == BV_DEAD && bv_sand_impact_z > 0) bv_ball_position = bv_sand_impact;
    if (bv_shadow != world)
    {
        if (bv_ball_position_z > BV_RADIUS && BV_InCourt(bv_ball_position))
        {
            setmodel(bv_shadow, "progs/bv_shadow.mdl");
            setorigin(bv_shadow, '0 0 1' * (BV_SAND_TOP + 0.1) +
                '1 0 0' * bv_ball_position_x + '0 1 0' * bv_ball_position_y);
        }
        else bv_shadow.modelindex = 0;
    }
};
