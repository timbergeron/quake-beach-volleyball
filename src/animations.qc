// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* Body and view model share frame ranges. Quake blends to each new pose over
 * 0.1 seconds, in a straight line. That suits the slower 24 Hz clips, which get
 * a new sample at that cadence. A sprint or an arm swing turns too far in that
 * time and its limbs would shrink, so those clips have a pose for every server
 * step instead and the blend never has far to go.
 * Contact and movement remain owned by gameplay, never by animation frames.
 */
const float BV_POSE_BLEND = 0.1;
// Below this pace a stride changes slowly enough for the engine's own blend.
const float BV_SMOOTH_PACE = 70;
// A jog opens into a run above the first pace, and settles again below the second.
const float BV_RUN_PACE = 116;
const float BV_JOG_PACE = 104;
float(float start, float count, float phase, float looping) BV_AnimationFrame =
{
    if (looping) phase = phase - floor(phase);
    else phase = BV_Clamp(phase, 0, 1);
    if (looping) return start + floor(phase * count);
    return start + floor(phase * (count - 1));
};

float(entity player, float start) BV_StepsEveryPose =
{
    local vector horizontal;
    if (start >= BV_ANIM_SMOOTH && start < BV_ANIM_SMOOTH_END) return TRUE;
    if (start < BV_ANIM_RUN || start >= BV_ANIM_SPLIT_STEP) return FALSE;
    horizontal = player.velocity;
    horizontal_z = 0;
    return vlen(horizontal) >= BV_SMOOTH_PACE;
};

// The first pose of these clips is the one already on screen.
float(entity player, float start) BV_JoinsClip =
{
    local float from;
    from = player.bv_anim_clip;
    if (start == BV_ANIM_TAKEOFF) return from == BV_ANIM_APPROACH;
    if (start == BV_ANIM_ATTACK_LOAD || start == BV_ANIM_ATTACK_SWING)
        return from == BV_ANIM_ATTACK_LOAD || (from == BV_ANIM_TAKEOFF &&
            player.frame >= BV_ANIM_TAKEOFF + BV_ANIM_TAKEOFF_COUNT - 3);
    if (start == BV_ANIM_SPIKE || start == BV_ANIM_ROLL || start == BV_ANIM_CUT)
        return from == BV_ANIM_ATTACK_SWING;
    if (start == BV_ANIM_FLOAT_SERVE)
        return from == BV_ANIM_FLOAT_LOAD && player.frame >= BV_ANIM_FLOAT_LOAD + BV_ANIM_FLOAT_LOAD_COUNT - 3;
    return FALSE;
};

/* How far ahead of the clock to sample a pose sent now, so that it is due when
 * the client has finished moving to it: one server step within a smooth clip,
 * and one whole blend when entering it from an unrelated pose.
 */
float(entity player, float start) BV_AnimLead =
{
    if (BV_StepsEveryPose(player, start) &&
        (player.bv_anim_clip == start || BV_JoinsClip(player, start))) return frametime;
    return BV_POSE_BLEND;
};

void(entity player, float start, float count, float phase, float looping) BV_Animation =
{
    local float hold;
    // Redirecting a stride midway through a client blend jumps straight to
    // the previous target pose. Finish that step before changing gait. The
    // logical direction still updates immediately, as do all ball actions.
    if (player.frame >= BV_ANIM_RUN && player.frame < BV_ANIM_SPLIT_STEP &&
        (start < BV_ANIM_SPLIT_STEP || start == BV_ANIM_RECEIVE_READ) &&
        time + 0.0001 < player.bv_anim_next)
    {
        player.bv_anim_clip = start;
        return;
    }
    hold = BV_AnimLead(player, start);
    if (hold < BV_POSE_BLEND) hold = 0;
    // The VM clock can land a few microseconds short on an exact 100 ms
    // boundary. Waiting another server tick introduces a visible pause.
    if (player.bv_anim_clip != start || time + 0.0001 >= player.bv_anim_next)
    {
        player.frame = BV_AnimationFrame(start, count, phase, looping);
        player.weaponframe = player.frame;
        player.bv_anim_next = time + hold;
    }
    player.bv_anim_clip = start;
};

// Seconds an athlete takes to swing or drive up to the ball, and the whole follow-through.
const float BV_PASS_SWING = 0.17;
const float BV_STROKE_FINISH = 0.75;
const float BV_JUMP_SET_FINISH = 0.46;
// Seconds from takeoff to a full bow, and from contact to a held finish.
const float BV_ATTACK_DRAW = 0.28;
const float BV_ATTACK_SWING = 0.2;
const float BV_ATTACK_FINISH = 0.5;
// The approach phase with both feet planted and the arms still behind, and the
// one with the arms passing the hips.
const float BV_ATTACK_LOADED = BV_APPROACH_CLOSE;
const float BV_ATTACK_DRIVE = 0.78;

void(entity player) BV_ResetAnimation =
{
    player.bv_anim_clip = -1;
    player.bv_low_until = player.bv_yield_at = player.bv_rescue_frame = 0;
    player.bv_runout = player.bv_strike_drift = '0 0 0';
    player.bv_brace_side = player.bv_brake_at = player.bv_brake_side = 0;
    player.bv_chase_bump = player.bv_open_side = player.bv_signal_until = 0;
    player.bv_split_until = 0;
    player.bv_on_two = 0;
    player.bv_body_yaw = player.angles_y;
    player.bv_covering = FALSE;
    player.bv_slide_side = 0;
    player.bv_getup_at = 0;
    player.bv_anim_started = -1;
    player.bv_anim_next = 0;
    player.bv_anim_phase = 0;
    player.bv_arrival_at = 0;
    player.bv_folding = 0;
    player.bv_anim_air = FALSE;
    player.bv_anim_air_started = time;
    player.bv_anim_cut = FALSE;
    player.bv_anim_swept = 0;
    player.bv_swing_phase = player.bv_swing_lag = 0;
    player.bv_pass_lane = BV_LANE_FRONT;
    player.bv_finish_started = 0;
};

/* Distance drives the stride: stopping does not reset it, and changing speed
 * cannot make the feet jump in phase.
 */
void(entity player, vector horizontal) BV_AnimateFootwork =
{
    local vector heading, left;
    local float start, count, forward, sideways, stride, previous, pace;
    stride = BV_STRIDE_RUN;
    heading = BV_Heading(player.v_angle_y);
    // The bot's gaze can be a half turn ahead of the shirt during a chase.
    if (player.bv_isbot) heading = BV_Heading(player.angles_y);
    left = '-1 1 0';
    left_x = -heading_y; left_y = heading_x;
    forward = horizontal * heading;
    sideways = horizontal * left;
    // Give the current gait a small overlap at each diagonal. Small changes
    // to a forecast should not alternate two poses midway through a blend.
    previous = player.bv_anim_clip;
    if ((previous == BV_ANIM_RUN || previous == BV_ANIM_JOG) && forward > 0) forward = forward * 1.2;
    if (previous == BV_ANIM_BACKPEDAL && forward < 0) forward = forward * 1.2;
    if (previous == BV_ANIM_SHUFFLE_L && sideways > 0) sideways = sideways * 1.2;
    if (previous == BV_ANIM_SHUFFLE_R && sideways < 0) sideways = sideways * 1.2;
    start = BV_ANIM_RUN; count = BV_ANIM_RUN_COUNT;
    if (forward < -fabs(sideways)) { start = BV_ANIM_BACKPEDAL; count = BV_ANIM_BACKPEDAL_COUNT; stride = BV_STRIDE_BACKPEDAL; }
    if (sideways > fabs(forward)) { start = BV_ANIM_SHUFFLE_L; count = BV_ANIM_SHUFFLE_L_COUNT; stride = BV_STRIDE_SHUFFLE_L; }
    if (sideways < -fabs(forward)) { start = BV_ANIM_SHUFFLE_R; count = BV_ANIM_SHUFFLE_R_COUNT; stride = BV_STRIDE_SHUFFLE_R; }
    if (start == BV_ANIM_RUN)
    {
        // Short quick steps to get going, then a long stride. Both gaits land
        // the same foot at the same phase, so the change keeps step.
        pace = BV_RUN_PACE;
        if (previous == BV_ANIM_RUN) pace = BV_JOG_PACE;
        if (vlen(horizontal) < pace) { start = BV_ANIM_JOG; count = BV_ANIM_JOG_COUNT; stride = BV_STRIDE_JOG; }
    }
    pace = vlen(horizontal) / stride;
    player.bv_anim_phase = player.bv_anim_phase + pace * frametime;
    BV_Animation(player, start, count, player.bv_anim_phase +
        pace * BV_AnimLead(player, start) + 0.5 / count, TRUE);
};

// The moving hand estimate can pass through the ball long before the setter
// gets there. Run through the chase, allowing the last step for the gather.
float(entity player, vector horizontal) BV_ChasingBall =
{
    if (!player.bv_isbot || !(player.flags & FL_ONGROUND)) return FALSE;
    if (player.bv_action == 2 && player.bv_arrival_at - time <= 0.48) return FALSE;
    return player.bv_arrival_at - time > 0.26 && vlen(horizontal) > 20 &&
        vlen(player.bv_goal - player.origin) > 15;
};

/* Gather low during the approach. Save the join and lift for the last step,
 * including when the receive button has been held since the serve.
 */
void(entity player, float elapsed, vector horizontal) BV_AnimatePassLoad =
{
    local float start, count, phase, arrival;
    arrival = BV_ReadPlatform(player);
    if (player.bv_rescue_frame && arrival <= 0.23)
    {
        BV_Animation(player, player.bv_rescue_frame, 1, 0, FALSE);
        return;
    }
    if (arrival < BV_PASS_SWING + 0.1 && elapsed > 0.1)
    {
        start = BV_ANIM_PASS_SWING; count = BV_ANIM_PASS_SWING_COUNT;
        if (player.bv_pass_lane == BV_LANE_LEFT) { start = BV_ANIM_PASS_SWING_L; count = BV_ANIM_PASS_SWING_L_COUNT; }
        if (player.bv_pass_lane == BV_LANE_RIGHT) { start = BV_ANIM_PASS_SWING_R; count = BV_ANIM_PASS_SWING_R_COUNT; }
        if (player.bv_pass_lane == BV_LANE_LOW) { start = BV_ANIM_PASS_SWING_LOW; count = BV_ANIM_PASS_SWING_LOW_COUNT; }
        BV_Animation(player, start, count, 1 - (arrival - 0.1) / BV_PASS_SWING, FALSE);
        return;
    }
    phase = BV_Clamp(elapsed / 0.25, 0, BV_Clamp(1 - (arrival - 0.3) / 0.3, 0.52, 1));
    if (vlen(horizontal) > 60 && arrival > 0.32)
    {
        // Run to the ball with free arms; join them only on arrival.
        BV_AnimateFootwork(player, horizontal);
        return;
    }
    BV_Animation(player, BV_ANIM_PASS_LOAD, BV_ANIM_PASS_LOAD_COUNT, phase, FALSE);
};

/* Hands wait folded at the chest under a high ball, rise above the forehead as
 * it drops, and the legs drive so the blended pose arrives with it. The ball
 * meets the fingertips a little before the centre of the contact zone.
 */
void(entity player, float elapsed, vector horizontal) BV_AnimateSetLoad =
{
    local float arrival, phase, driving;
    arrival = BV_ReadPlatform(player) - 0.04;
    if (player.bv_isbot && player.bv_arrival_at > 0 && !player.bv_on_two)
    {
        // The last stride can carry a moving setter beyond the static
        // hand estimate. Use the descending intercept to start gathering.
        arrival = player.bv_arrival_at - time;
        if (arrival < 0.16 && vlen(horizontal) > 60) player.bv_pass_lane = BV_LANE_LOW;
    }
    // A low ball can hang around the hands; do not sink again once driving.
    driving = BV_PASS_SWING + 0.1;
    if (player.bv_anim_clip == BV_ANIM_SET_TOUCH || player.bv_anim_clip == BV_ANIM_SET_TOUCH_SPLIT) driving = 0.6;
    phase = elapsed / 0.38;
    if (arrival < driving && elapsed > 0.1)
    {
        phase = 1 - (arrival - 0.1) / BV_PASS_SWING;
        if (player.bv_pass_lane == BV_LANE_LOW && (player.flags & FL_ONGROUND))
            BV_Animation(player, BV_ANIM_SET_TOUCH_SPLIT, BV_ANIM_SET_TOUCH_SPLIT_COUNT, phase, FALSE);
        else BV_Animation(player, BV_ANIM_SET_TOUCH, BV_ANIM_SET_TOUCH_COUNT, phase, FALSE);
        return;
    }
    // Open the window on the last step. With no reachable ball the read
    // returns ten seconds, leaving both views at the low gather.
    phase = BV_Clamp(phase, 0, BV_Clamp(1 - (arrival - 0.32) / 0.65, 0.42, 1));
    if (vlen(horizontal) > 60 && arrival > 0.50)
    {
        // Run under the ball with free arms; the hands go up on arrival.
        BV_AnimateFootwork(player, horizontal);
        return;
    }
    BV_Animation(player, BV_ANIM_SET_LOAD, BV_ANIM_SET_LOAD_COUNT, phase, FALSE);
};

/* The held finish outlasts the gameplay recovery. A new input ends it at once,
 * and running off ends it when the hands would part.
 */
float(entity player, float airborne, vector horizontal) BV_StrokeFinishing =
{
    local float age;
    if (!player.bv_finish_started || (player.bv_kind != BV_PASS && player.bv_kind != BV_SET) || player.bv_preparing || player.bv_armed_until > time) return FALSE;
    if (player.bv_finish_started <= player.bv_dive_until) return FALSE;
    age = time - player.bv_finish_started;
    if (age < 0 || age >= BV_STROKE_FINISH) return FALSE;
    if (player.bv_kind == BV_SET && player.bv_pass_lane == BV_LANE_JUMP)
        return age < BV_JUMP_SET_FINISH;
    if (airborne) return FALSE;
    if (age >= 0.18 && vlen(horizontal) > 60) player.bv_folding = TRUE;
    if (age < 0.36 || !player.bv_folding) return TRUE;
    // Do not raise the arms again when this run stops.
    player.bv_finish_started = 0;
    return FALSE;
};

// Sample the authored parting/fold on the way back to running. Once the
// player pushes off, braking again must never pull the hands back overhead.
float(entity player) BV_FinishPhase =
{
    local float age, phase;
    age = time - player.bv_last_contact;
    phase = age / BV_STROKE_FINISH;
    if (player.bv_folding && age < 0.36)
        phase = 0.5 + (age - 0.18) * 2;
    return phase;
};

void(entity player) BV_AnimatePass =
{
    local float start, count;
    if (player.bv_rescue_frame)
    {
        start = player.bv_rescue_frame;
        count = BV_ANIM_SAVE_L_COUNT;
        if (start == BV_ANIM_CHASE_BUMP) count = BV_ANIM_CHASE_BUMP_COUNT;
        if (start == BV_ANIM_DIG) count = BV_ANIM_DIG_COUNT;
        BV_Animation(player, start, count, (time - player.bv_last_contact + 0.001) / 0.3, FALSE);
        return;
    }
    start = BV_PlatformFrame(player.bv_pass_lane);
    count = BV_ANIM_PASS_COUNT;
    // A lunge or a dropped knee digs in as the ball leaves.
    if (player.bv_pass_lane && player.bv_pass_lane <= BV_LANE_LOW && player.bv_anim_clip != start && (player.flags & FL_ONGROUND))
        BV_SandPuff(player.origin, 7);
    BV_Animation(player, start, count, BV_FinishPhase(player), FALSE);
};

void(entity player) BV_AnimateSet =
{
    local float start, count;
    if (player.bv_pass_lane == BV_LANE_JUMP)
    {
        // Landing during recovery must not replay a standing set.
        BV_Animation(player, BV_ANIM_JUMP_SET, BV_ANIM_JUMP_SET_COUNT,
            (time - player.bv_last_contact) / BV_JUMP_SET_FINISH, FALSE);
        return;
    }
    start = BV_ANIM_SET; count = BV_ANIM_SET_COUNT;
    if (player.bv_pass_lane == BV_LANE_BACK) { start = BV_ANIM_BACK_SET; count = BV_ANIM_BACK_SET_COUNT; }
    if (player.bv_pass_lane == BV_LANE_LOW)
    {
        start = BV_ANIM_SET_SPLIT; count = BV_ANIM_SET_SPLIT_COUNT;
        if (player.bv_anim_clip != start) BV_SandPuff(player.origin, 7);
    }
    BV_Animation(player, start, count, BV_FinishPhase(player), FALSE);
};

/* The last two steps count down to the jump that meets this ball at its peak.
 * Until then the attacker keeps running or waiting with free arms.
 */
void(entity player, float elapsed, vector horizontal) BV_AnimateApproach =
{
    local float wait, phase, latest;
    // An athlete who has not jumped yet stays loaded. Bots do jump on time, so
    // theirs may swing the arms through while the feet are still down.
    latest = BV_ATTACK_LOADED;
    wait = BV_TakeoffTime();
    if (player.bv_isbot && player.bv_plan_kind == BV_SPIKE && player.bv_arrival_at > time)
        wait = BV_ApproachWait(player.bv_arrival_at - time);
    if (player.bv_isbot && wait > -0.1 && vlen(player.bv_goal - player.origin) < 45) latest = 1;
    if (wait > BV_ATTACK_APPROACH)
    {
        if (vlen(horizontal) > 20) BV_AnimateFootwork(player, horizontal);
        else BV_Animation(player, BV_ANIM_READY, BV_ANIM_READY_COUNT, time / 1.2, TRUE);
        return;
    }
    phase = elapsed / BV_ATTACK_APPROACH;
    if (wait > -0.5) phase = 1 - wait / BV_ATTACK_APPROACH;
    // Let the first blend land on the setup foot. A late read can join
    // further into the approach, but a revised forecast cannot undo a plant.
    if (player.bv_anim_clip != BV_ANIM_APPROACH)
        phase = phase + BV_APPROACH_FIRST;
    else
    {
        phase = phase + frametime / BV_ATTACK_APPROACH;
        phase = BV_Clamp(phase, (player.frame - BV_ANIM_APPROACH) / (BV_ANIM_APPROACH_COUNT - 1), 1);
    }
    phase = phase + 0.0001;
    BV_Animation(player, BV_ANIM_APPROACH, BV_ANIM_APPROACH_COUNT, BV_Clamp(phase, 0, latest), FALSE);
};

// The approach may leave the sand at any point of its two-arm lift. Pick the
// takeoff up at the same place, so the arms carry on without a second swing.
float(entity player) BV_TakeoffSweep =
{
    local float phase;
    if (player.bv_anim_clip != BV_ANIM_APPROACH) return BV_TAKEOFF_DRIVE;
    phase = (player.frame - BV_ANIM_APPROACH) / (BV_ANIM_APPROACH_COUNT - 1);
    if (phase <= BV_ATTACK_LOADED) return 0;
    if (phase <= BV_ATTACK_DRIVE)
        return BV_TAKEOFF_DRIVE * (phase - BV_ATTACK_LOADED) / (BV_ATTACK_DRIVE - BV_ATTACK_LOADED);
    return BV_TAKEOFF_DRIVE + (BV_TAKEOFF_LIFT - BV_TAKEOFF_DRIVE) * (phase - BV_ATTACK_DRIVE) / (1 - BV_ATTACK_DRIVE);
};

/* Draw the bow on the way up and hold it, then swing so the arm meets the ball.
 * With the usual notice the swing runs at its filmed speed. A late release or a
 * short jump spends whatever time is left on the same path, only faster.
 */
void(entity player, float age) BV_AnimateAttackAir =
{
    local float arrival, share, phase;
    arrival = BV_SwingTime(player);
    phase = age / BV_ATTACK_DRAW + player.bv_anim_swept;
    if (player.bv_anim_clip == BV_ANIM_TAKEOFF && player.bv_swing_phase > phase) phase = player.bv_swing_phase;
    if (arrival < BV_ATTACK_SWING + frametime)
    {
        share = 1;
        if (player.bv_anim_clip == BV_ANIM_TAKEOFF && phase < 0.9)
        {
            // Finish drawing first, in the first part of the time that is left.
            if (arrival * 0.4 > frametime) share = frametime / (arrival * 0.4);
            player.bv_swing_phase = phase + (1 - phase) * share;
            BV_Animation(player, BV_ANIM_TAKEOFF, BV_ANIM_TAKEOFF_COUNT, player.bv_swing_phase, FALSE);
            return;
        }
        if (arrival > frametime) share = frametime / arrival;
        if (player.bv_anim_clip != BV_ANIM_ATTACK_SWING) player.bv_swing_phase = 0;
        player.bv_swing_phase = player.bv_swing_phase + (1 - player.bv_swing_phase) * share;
        BV_Animation(player, BV_ANIM_ATTACK_SWING, BV_ANIM_ATTACK_SWING_COUNT,
            player.bv_swing_phase + 0.5 / (BV_ANIM_ATTACK_SWING_COUNT - 1), FALSE);
        return;
    }
    player.bv_swing_phase = 0;
    if (phase < 1)
        BV_Animation(player, BV_ANIM_TAKEOFF, BV_ANIM_TAKEOFF_COUNT,
            phase + BV_AnimLead(player, BV_ANIM_TAKEOFF) / BV_ATTACK_DRAW, FALSE);
    else BV_Animation(player, BV_ANIM_ATTACK_LOAD, BV_ANIM_ATTACK_LOAD_COUNT,
        (phase - 1) * BV_ATTACK_DRAW / 0.25, FALSE);
};

/* The follow-through runs on from the swing. If the ball was met early, the
 * unfinished part of the swing is played first, within a few server steps.
 */
void(entity player, float start, float count, float elapsed, float duration) BV_AnimateHit =
{
    local float from, behind;
    from = player.bv_anim_clip;
    if (player.bv_swing_hit != player.bv_last_contact)
    {
        player.bv_swing_hit = player.bv_last_contact;
        player.bv_swing_lag = 0;
        if (from == BV_ANIM_ATTACK_SWING || from == BV_ANIM_JUMP_SERVE)
            player.bv_swing_lag = (1 - player.bv_swing_phase) * BV_ATTACK_SWING;
        if (from == BV_ANIM_ATTACK_LOAD || from == BV_ANIM_TAKEOFF)
            player.bv_swing_lag = BV_ATTACK_SWING;
    }
    // The end of the jump serve is this same swing.
    if (from == BV_ANIM_JUMP_SERVE) player.bv_anim_clip = BV_ANIM_ATTACK_SWING;
    elapsed = elapsed + frametime;
    behind = player.bv_swing_lag * BV_Clamp(1 - elapsed / BV_SWING_CATCH_UP, 0, 1) - elapsed;
    if (behind > 0.01 && start != BV_ANIM_FLOAT_SERVE)
    {
        BV_Animation(player, BV_ANIM_ATTACK_SWING, BV_ANIM_ATTACK_SWING_COUNT, 1 - behind / BV_ATTACK_SWING, FALSE);
        return;
    }
    if (start == BV_ANIM_FLOAT_SERVE) elapsed = elapsed - frametime + BV_AnimLead(player, start);
    BV_Animation(player, start, count, elapsed / duration, FALSE);
};

// Whether the latest contact was an arm swing during the latest jump.
float(entity player) BV_SwungInAir =
{
    if (player.bv_last_contact < player.bv_anim_air_started) return FALSE;
    // Back on the sand before this contact: a standing hit.
    if (!player.bv_anim_air && player.bv_anim_started < player.bv_last_contact) return FALSE;
    if (player.bv_kind == BV_SERVE) return player.bv_serve_style == BV_TOPSPIN_SERVE;
    return player.bv_kind == BV_SPIKE || player.bv_kind == BV_ROLL;
};

// Read an incoming attack at the hand plane. Once the blocker commits to
// a side, keep it through the rebound. The hand sweeps follow that same shift.
.float bv_guard_started;
void(entity player, float airborne) BV_AnimateBlock =
{
    local vector heading, left, relative;
    local float phase, sideways, crossing, start, count, wait;
    if (!airborne)
    {
        if (player.bv_anim_clip != BV_ANIM_BLOCK_LOAD) player.bv_guard_started = time;
        phase = (time - player.bv_guard_started + 0.1) / 0.28;
        // Read the set while moving. Time the dip to the last step, then
        // let the palms lead up. A manual jump always has priority.
        if (bv_ball_state == BV_LIVE && bv_touches == 2)
        {
            wait = BV_TakeoffTime() - 0.08;
            if (player.bv_isbot && player.bv_block_jump_at) wait = player.bv_block_jump_at - time;
            if (wait > 0) phase = (0.36 - wait) / 0.28;
        }
        BV_Animation(player, BV_ANIM_BLOCK_LOAD, BV_ANIM_BLOCK_LOAD_COUNT, phase, FALSE);
        return;
    }
    if (player.bv_block_contacted && player.bv_fold_clip)
    {
        phase = (time - player.bv_last_contact + 0.085) / 0.25;
        // A late touch starts in retraction so the arms clear the tape
        // during the next 100 ms blend on the way down.
        if (time - player.bv_block_started > 0.41) phase = BV_Clamp(phase, 0.67, 1);
        if (time - player.bv_block_started > 0.52) phase = 1;
        if (player.bv_fold_clip >= BV_ANIM_ROOF_C)
            BV_Animation(player, player.bv_fold_clip, BV_ANIM_ROOF_C_COUNT, 0.5 + (phase >= 0.67) * 0.5, FALSE);
        else BV_Animation(player, player.bv_fold_clip, BV_ANIM_FOLD_C_L_COUNT, phase, FALSE);
        return;
    }
    heading = BV_Heading(player.v_angle_y);
    left = '0 0 0';
    left_x = -heading_y; left_y = heading_x;
    sideways = player.bv_block_normal * left;
    if (player.bv_anim_clip == BV_ANIM_BLOCK_L) sideways = 1;
    else if (player.bv_anim_clip == BV_ANIM_BLOCK_R) sideways = -1;
    else if (!player.bv_block_contacted && bv_ball_state == BV_LIVE &&
             bv_ball.velocity_x * BV_Team(player) > 80)
    {
        relative = bv_ball.origin - player.origin;
        crossing = (-16 * BV_Team(player) - relative_x) / bv_ball.velocity_x;
        if (crossing >= 0 && crossing < 0.32)
        {
            relative = relative + (bv_ball.velocity - player.velocity) * crossing;
            if (fabs(relative_y) <= 14) sideways = relative_y * left_y / 32;
        }
    }
    start = BV_ANIM_BLOCK_PIKE; count = BV_ANIM_BLOCK_PIKE_COUNT;
    if (sideways > 0.14) { start = BV_ANIM_BLOCK_L; count = BV_ANIM_BLOCK_L_COUNT; }
    if (sideways < -0.14) { start = BV_ANIM_BLOCK_R; count = BV_ANIM_BLOCK_R_COUNT; }
    // Lead the blend into the press, then bring the arms back before touchdown.
    phase = (time - player.bv_block_started + 0.08) / 0.62;
    BV_Animation(player, start, count, phase, FALSE);
};

/* The legs stay loaded until the player jumps, then drive with the takeoff.
 * A late jump shortens the lift and bow; the swing itself keeps its pace.
 */
float(entity player, float phase, float airborne, float apex) BV_JumpServePhase =
{
    local float left;
    if (!airborne) return BV_Clamp(phase, 0, BV_JUMP_SERVE_LOAD);
    left = phase - (time - player.bv_anim_air_started) / apex;
    if (left <= BV_JUMP_SERVE_LOAD || left >= BV_JUMP_SERVE_DRAWN || phase >= BV_JUMP_SERVE_DRAWN) return phase;
    return BV_JUMP_SERVE_LOAD + (BV_JUMP_SERVE_DRAWN - BV_JUMP_SERVE_LOAD) *
        (phase - left) / (BV_JUMP_SERVE_DRAWN - left);
};

.float bv_puff_next;
void(entity player) BV_Animate =
{
    local vector horizontal;
    local float start, count, elapsed, age, phase, airborne, attack, swung, apex;
    horizontal = player.velocity;
    horizontal_z = 0;
    airborne = !(player.flags & FL_ONGROUND);
    if (airborne && !player.bv_anim_air)
    {
        player.bv_anim_air_started = time;
        player.bv_anim_swept = BV_TakeoffSweep(player);
        if (player.bv_anim_clip == BV_ANIM_APPROACH) BV_SandPuff(player.origin, 10);
    }
    if (!airborne && player.bv_anim_air)
    {
        player.bv_anim_started = time;
        // Block clips already retract into bent knees. Skip the overhead
        // takeoff pose at the start of a generic landing.
        if (player.bv_anim_clip == BV_ANIM_BLOCK_PIKE || player.bv_anim_clip == BV_ANIM_BLOCK_L ||
            player.bv_anim_clip == BV_ANIM_BLOCK_R ||
            (player.bv_anim_clip >= BV_ANIM_FOLD_C_L && player.bv_anim_clip < BV_ANIM_ACK) ||
            (player.bv_anim_clip >= BV_ANIM_ROOF_C && player.bv_anim_clip <= BV_ANIM_ROOF_R))
            player.bv_anim_started = time - 0.14;
        if (time - player.bv_anim_air_started > 0.2)
            BV_SandPuff(player.origin, 14);
    }
    if (!airborne && player.bv_dive_until > time && time >= player.bv_puff_next)
    {
        BV_SandPuff(player.origin + '1 0 0' * player.velocity_x * 0.1 +
            '0 1 0' * player.velocity_y * 0.1, 9);
        player.bv_puff_next = time + 0.07;
    }
    player.bv_anim_air = airborne;
    age = time - player.bv_anim_air_started;
    if (bv_ball_state == BV_HELD && bv_holder == player)
    {
        BV_Animation(player, BV_ANIM_CARRY, BV_ANIM_CARRY_COUNT, 0.5 * (BV_GripTurn() >= 0.5), FALSE);
        return;
    }
    if (bv_match && (bv_match_phase == BV_MATCH_SERVE ||
        (bv_match_phase == BV_MATCH_RALLY && player.bv_signal_until > time)) &&
        player != bv_server && BV_Team(player) == bv_serving_team && !airborne &&
        !player.bv_preparing && !player.bv_blocking && vlen(horizontal) < 20)
    {
        BV_Animation(player, BV_ANIM_SIGNAL, BV_ANIM_SIGNAL_COUNT, time - bv_carry_start > 0.26, FALSE);
        return;
    }
    if (player.bv_yield_at && time >= player.bv_yield_at && time < player.bv_yield_at + 0.32 &&
        !airborne && !player.bv_preparing && player.bv_dive_until <= time && !player.bv_blocking)
    {
        BV_Animation(player, BV_ANIM_YIELD, BV_ANIM_YIELD_COUNT,
            (time - player.bv_yield_at) / 0.2, FALSE);
        return;
    }
    if (bv_match && !airborne && vlen(horizontal) < 30 &&
        BV_Team(player) != bv_serving_team && (bv_match_phase == BV_MATCH_SERVE ||
        (bv_match_phase == BV_MATCH_RALLY && player.bv_split_until > time && !player.bv_preparing)))
    {
        elapsed = -1;
        if (bv_server.bv_serve_contact)
            elapsed = time - bv_server.bv_prepare_started -
                BV_TossSpeed(bv_server) / BV_Clamp(autocvar_bv_gravity, 100, 800);
        if (bv_match_phase == BV_MATCH_RALLY) elapsed = time + 0.14 - player.bv_split_until;
        if (elapsed < -0.22 || elapsed > 0.14)
            BV_Animation(player, BV_ANIM_RECEIVE_READ, BV_ANIM_RECEIVE_READ_COUNT,
                (elapsed + 0.65) / 0.43, FALSE);
        else BV_Animation(player, BV_ANIM_SPLIT_STEP, BV_ANIM_SPLIT_STEP_COUNT,
            (elapsed + 0.22) / 0.36, FALSE);
        return;
    }
    if (player.bv_blocking || (airborne && player.bv_block_started && player.bv_block_contacted))
    {
        // A blocker may enter the permitted zone while still running.
        // Leave room for the last step, and absorb a landing before another dip.
        if (!airborne && player.bv_anim_started > 0 && time < player.bv_anim_started + 0.3)
            BV_Animation(player, BV_ANIM_LAND, BV_ANIM_LAND_COUNT,
                (time - player.bv_anim_started) / 0.3, FALSE);
        else if (!airborne && player.bv_isbot && player.bv_block_jump_at > time + 0.32 &&
            vlen(horizontal) > 60)
            BV_AnimateFootwork(player, horizontal);
        else
            BV_AnimateBlock(player, airborne);
        return;
    }
    if (player.bv_dive_until > time)
    {
        start = BV_ANIM_DIVE;
        if (player.bv_slide_side > 0) start = BV_ANIM_SLIDE_L;
        if (player.bv_slide_side < 0) start = BV_ANIM_SLIDE_R;
        // Hold the joined platform for the whole playable window. The
        // next target after that window is the brace, even on a miss.
        elapsed = player.bv_dive_until - time;
        phase = (0.55 - elapsed) / 0.48;
        if (elapsed <= 0.30 && elapsed >= 0.05)
            phase = (BV_DiveFrame(player) - start) / (BV_ANIM_DIVE_COUNT - 1);
        if (elapsed < 0.05 && player.frame == BV_DiveFrame(player)) player.bv_anim_next = 0;
        BV_Animation(player, start, BV_ANIM_DIVE_COUNT, phase, FALSE);
        return;
    }
    // Bots clear the active dive timer to release their steering lock.
    // Keep the independent recovery clock until the knees are under them.
    elapsed = player.bv_getup_at;
    if (player.bv_dive_until > 0) elapsed = player.bv_dive_until;
    if (elapsed > 0 && time < elapsed + 0.67)
    {
        start = BV_ANIM_GETUP;
        if (player.bv_slide_side > 0) start = BV_ANIM_RISE_L;
        if (player.bv_slide_side < 0) start = BV_ANIM_RISE_R;
        BV_Animation(player, start, BV_ANIM_GETUP_COUNT, (time - elapsed + 0.05) / 0.67, FALSE);
        return;
    }
    if (player.bv_brake_at && !airborne && !player.bv_preparing &&
        player.bv_armed_until <= time && time - player.bv_brake_at < 0.52)
    {
        // Enter directly at the hand brace. No platform or dive window.
        start = BV_ANIM_RISE_L;
        if (player.bv_brake_side < 0) start = BV_ANIM_RISE_R;
        BV_Animation(player, start, BV_ANIM_RISE_L_COUNT, (time - player.bv_brake_at) / 0.52, FALSE);
        return;
    }
    elapsed = time - player.bv_last_contact;
    if (BV_StrokeFinishing(player, airborne, horizontal) ||
        (player.bv_recover_until > time && (player.bv_kind == BV_PASS || player.bv_kind == BV_SET)))
    {
        if (player.bv_kind == BV_SET) BV_AnimateSet(player);
        else BV_AnimatePass(player);
        return;
    }
    swung = BV_SwungInAir(player);
    if (swung && !airborne && player.bv_kind != BV_ROLL && !player.bv_preparing && player.bv_armed_until <= time)
    {
        age = time - player.bv_anim_started;
        if (player.bv_brace_side && age < 0.68)
        {
            if (age < 0.10)
                BV_Animation(player, BV_ANIM_BALANCE, BV_ANIM_BALANCE_COUNT, player.bv_brace_side < 0, FALSE);
            else
            {
                start = BV_ANIM_RISE_L;
                if (player.bv_brace_side < 0) start = BV_ANIM_RISE_R;
                BV_Animation(player, start, BV_ANIM_RISE_L_COUNT, (age - 0.10) / 0.58, FALSE);
            }
            return;
        }
        // Release the planted feet with the first actual step.
        if (age >= 0.2 && vlen(horizontal) > 20)
        {
            player.bv_brace_side = 0;
            player.bv_anim_started = time - 0.5;
        }
        else if (age < 0.5)
        {
            BV_Animation(player, BV_ANIM_ATTACK_LAND, BV_ANIM_ATTACK_LAND_COUNT, age / 0.5, FALSE);
            return;
        }
    }
    swung = (swung && airborne && !player.bv_preparing);
    // An attack keeps its finish until the feet are down.
    if (player.bv_recover_until > time || swung)
    {
        phase = player.bv_recovery;
        start = BV_HitFrame(player, swung);
        count = BV_ANIM_ROLL_COUNT;
        if (start == BV_ANIM_SPIKE) count = BV_ANIM_SPIKE_COUNT;
        if (start == BV_ANIM_CUT) count = BV_ANIM_CUT_COUNT;
        if (start == BV_ANIM_FLOAT_SERVE) count = BV_ANIM_FLOAT_SERVE_COUNT;
        if (player.bv_kind == BV_SERVE && swung) phase = BV_ATTACK_FINISH;
        BV_AnimateHit(player, start, count, elapsed, phase);
        if (player.bv_anim_clip == BV_ANIM_CUT && player.bv_anim_cut < 0)
            player.weaponframe = BV_VIEW_ANIM_CUT_AWAY + player.frame - BV_ANIM_CUT;
        return;
    }
    if (player.bv_preparing || player.bv_armed_until > time)
    {
        elapsed = time - player.bv_prepare_started;
        if (player.bv_serve_contact)
        {
            start = BV_ANIM_FLOAT_LOAD; count = BV_ANIM_FLOAT_LOAD_COUNT;
            // Time both loads to the actual toss apex, even at non-default gravity.
            // The hand is there as soon as the ball is worth hitting.
            // The palm keeps its pace with the ball up to the release.
            apex = BV_TossSpeed(player) / BV_Clamp(autocvar_bv_gravity, 100, 800);
            phase = BV_SERVE_EARLY_MANUAL;
            if (player.bv_assisted) phase = BV_SERVE_EARLY;
            phase = (elapsed + frametime - BV_POSE_BLEND) / (apex - BV_POSE_BLEND - phase);
            phase = (BV_POSE_BLEND + (apex - BV_POSE_BLEND) * phase) / apex;
            if (player.bv_serve_style == BV_TOPSPIN_SERVE)
            {
                // A server who stays on the sand has no airborne bow.
                if (!airborne && phase > 0.5) phase = BV_Clamp(phase, 0.7, 1);
                else
                {
                    start = BV_ANIM_JUMP_SERVE; count = BV_ANIM_JUMP_SERVE_COUNT;
                    phase = BV_JumpServePhase(player, phase, airborne, apex);
                }
            }
            // The first engine blend ends at palm release in both rigs.
            // An exact 100 ms step can round down in the VM. Do not spend
            // the next entire blend holding the release and skip the plant.
            if (elapsed < 0.099)
            {
                phase = BV_FLOAT_LOAD_RELEASE / (BV_ANIM_FLOAT_LOAD_COUNT - 1);
                if (start == BV_ANIM_JUMP_SERVE) phase = BV_JUMP_SERVE_RELEASE / (BV_ANIM_JUMP_SERVE_COUNT - 1);
            }
            BV_Animation(player, start, count, phase, FALSE);
            // Remember how much of the swing is left in case the ball is met early.
            player.bv_swing_phase = BV_Clamp(1 - (1 - phase) * apex / BV_ATTACK_SWING, 0, 1);
            return;
        }
        // A tight pass shows the same two-hand preparation through takeoff.
        if (player.bv_on_two)
        {
            if (!airborne && vlen(horizontal) > 70) BV_AnimateFootwork(player, horizontal);
            else if (!airborne || age < 0.13)
                BV_Animation(player, BV_ANIM_SET_LOAD, BV_ANIM_SET_LOAD_COUNT, (elapsed + 0.08) / 0.24, FALSE);
            else if (player.bv_on_two == BV_SPIKE) BV_AnimateAttackAir(player, age);
            else BV_Animation(player, BV_ANIM_SET_TOUCH, BV_ANIM_SET_TOUCH_COUNT, (age - 0.1) / 0.17, FALSE);
            return;
        }
        /* Match hints describe the team plan, while the held input chooses
         * the actual stroke. Grounded RMB always loads a hand set, including
         * when the team is calling for an attack. Airborne RMB may be a roll.
         */
        attack = FALSE;
        if (player.bv_action == 1)
        {
            if (player.bv_mode == 3) attack = TRUE;
            if (player.bv_match_hint == BV_HINT_ATTACK) attack = TRUE;
            if (player.bv_plan_kind == BV_SPIKE) attack = TRUE;
            if (airborne && bv_ball.origin_z > player.origin_z + 36) attack = TRUE;
        }
        // Below the tape, airborne RMB still meets the ball with two hands.
        if (player.bv_action == 2 && airborne) attack = bv_ball.origin_z > BV_NET_HEIGHT;
        if (BV_IsReceiving(player)) attack = FALSE;
        if (attack)
        {
            if (airborne) BV_AnimateAttackAir(player, age);
            else BV_AnimateApproach(player, elapsed, horizontal);
            return;
        }
        if (BV_ChasingBall(player, horizontal)) BV_AnimateFootwork(player, horizontal);
        else if (player.bv_action == 2) BV_AnimateSetLoad(player, elapsed, horizontal);
        else BV_AnimatePassLoad(player, elapsed, horizontal);
        return;
    }
    if (airborne)
    {
        BV_Animation(player, BV_ANIM_TAKEOFF, BV_ANIM_TAKEOFF_COUNT,
            BV_Clamp((age + BV_AnimLead(player, BV_ANIM_TAKEOFF)) / BV_ATTACK_DRAW +
                BV_TAKEOFF_DRIVE, 0, BV_TAKEOFF_LIFT), FALSE);
        // A jump without an attack has no overhead target.
        player.weaponframe = BV_ANIM_READY;
        return;
    }
    if (player.bv_anim_started > 0 && time < player.bv_anim_started + 0.3)
    {
        BV_Animation(player, BV_ANIM_LAND, BV_ANIM_LAND_COUNT,
            (time - player.bv_anim_started) / 0.3, FALSE);
        return;
    }
    if (player.bv_covering && vlen(horizontal) <= 30)
    {
        BV_Animation(player, BV_ANIM_RECEIVE_READ, BV_ANIM_RECEIVE_READ_COUNT, 0.7, FALSE);
        return;
    }
    if (vlen(horizontal) > 20)
    {
        BV_AnimateFootwork(player, horizontal);
        return;
    }
    BV_Animation(player, BV_ANIM_READY, BV_ANIM_READY_COUNT, time / 1.2, TRUE);
};
