// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* Exercise clip selection through real player state, including frames
 * above 255, directional footwork, preparation, and the recovery boundary.
 */
void(entity player, vector offset, vector incoming) BV_PassTestBall =
{
    BV_TestReset(player);
    BV_ResetAnimation(player);
    player.v_angle_y = 0;
    player.velocity = '0 0 0';
    player.flags = player.flags | FL_ONGROUND;
    player.bv_dive_until = 0;
    player.bv_recover_until = 0;
    player.bv_serve_contact = 0;
    player.bv_mode = 1;
    player.bv_assisted = FALSE;
    bv_holder = world;
    bv_ball_state = BV_LIVE;
    BV_BeginPreparation(player, 1);
    BV_ContactZone(player, player.origin + '0 0 20');
    setorigin(bv_ball, bv_hand_position + offset);
    bv_ball.velocity = incoming;
    time = time + 0.4;
};

/* The platform waits low, swings to the side the ball reaches, and holds its
 * joined finish past the gameplay recovery without delaying the next input.
 */
void(entity player) BV_RunPassAnimationTests =
{
    local vector hand;
    local float radius, contact;
    BV_PassTestBall(player, '300 0 60', '-300 0 0');
    BV_Animate(player);
    BV_Assert("pass-waits-below-view", player.bv_anim_clip == BV_ANIM_PASS_LOAD &&
        player.weaponframe == BV_ANIM_PASS_LOAD + 3 && player.weaponframe == player.frame);
    player.velocity = '120 0 0';
    player.bv_anim_next = 0;
    BV_PassTestBall(player, '400 0 200', '-200 0 200');
    player.velocity = '120 0 0';
    BV_Animate(player);
    BV_Assert("pass-runs-with-free-arms-until-arrival", player.bv_anim_clip == BV_ANIM_RUN &&
        player.weaponframe == player.frame);

    BV_PassTestBall(player, '30 0 4', '-300 0 -40');
    BV_Animate(player);
    BV_Assert("pass-swings-platform-to-meet-ball", player.bv_anim_clip == BV_ANIM_PASS_SWING);
    BV_PassTestBall(player, '30 14 4', '-300 0 -40');
    hand = bv_hand_position; radius = bv_hand_radius;
    BV_Animate(player);
    BV_Assert("pass-left-ball-swings-left", player.bv_anim_clip == BV_ANIM_PASS_SWING_L);
    BV_Assert("pass-side-read-preserves-contact-zone", bv_hand_position == hand && bv_hand_radius == radius);
    BV_PassTestBall(player, '30 -14 4', '-300 0 -40');
    BV_Animate(player);
    BV_Assert("pass-right-ball-swings-right", player.bv_anim_clip == BV_ANIM_PASS_SWING_R);
    BV_PassTestBall(player, '30 0 -6', '-300 0 -100');
    BV_Animate(player);
    BV_Assert("pass-short-ball-goes-low", player.bv_anim_clip == BV_ANIM_PASS_SWING_LOW);
    BV_PassTestBall(player, '30 90 4', '-300 0 -40');
    BV_Animate(player);
    BV_Assert("pass-ignores-ball-out-of-reach", player.bv_anim_clip == BV_ANIM_PASS_LOAD);

    BV_PassTestBall(player, '4 -14 2', '-300 0 -40');
    BV_Contact(player, bv_ball.origin);
    contact = time;
    BV_Animate(player);
    BV_Assert("pass-contact-keeps-side", player.bv_kind == BV_PASS && player.frame == BV_ANIM_PASS_R);
    BV_Assert("pass-recovery-length-unchanged", player.bv_recover_until == contact + 0.24);
    time = contact + 0.32;
    BV_Animate(player);
    BV_Assert("joined-high-pass-before-release", player.frame == BV_ANIM_PASS_R + 3 &&
        player.weaponframe == player.frame);
    BV_Assert("pass-finish-outlasts-recovery", time > player.bv_recover_until &&
        player.bv_anim_clip == BV_ANIM_PASS_R);
    player.velocity = '120 0 0';
    time = contact + 0.4;
    BV_Animate(player);
    BV_Assert("pass-finish-yields-to-running", player.bv_anim_clip == BV_ANIM_RUN);
    player.velocity = '0 0 0';
    BV_BeginPreparation(player, 2);
    BV_Animate(player);
    BV_Assert("pass-finish-yields-to-new-input", player.bv_anim_clip == BV_ANIM_SET_LOAD);
    player.bv_preparing = 0;
    time = contact + 0.8;
    BV_Animate(player);
    BV_Assert("pass-finish-returns-to-ready", player.bv_anim_clip == BV_ANIM_READY);
};

/* Setters keep their hands folded under a high ball, rise with the legs as it
 * drops, and hold the reach past the gameplay recovery.
 */
void(entity player) BV_RunSetAnimationTests =
{
    local float contact, match, touches, team;
    BV_PassTestBall(player, '0 0 180', '0 0 0');
    BV_BeginPreparation(player, 2);
    time = time + 0.6;
    BV_Animate(player);
    BV_Assert("set-waits-folded-under-high-ball", player.bv_anim_clip == BV_ANIM_SET_LOAD &&
        player.frame < BV_ANIM_SET_LOAD + BV_ANIM_SET_LOAD_COUNT - 3 && player.frame > BV_ANIM_SET_LOAD + 2);
    player.velocity = '120 0 0';
    bv_ball.velocity = '120 0 120';
    player.bv_anim_next = 0;
    BV_Animate(player);
    BV_Assert("set-runs-with-free-arms-until-arrival", player.bv_anim_clip == BV_ANIM_RUN &&
        player.weaponframe == player.frame);

    BV_PassTestBall(player, '0 0 40', '0 0 -200');
    BV_BeginPreparation(player, 2);
    BV_ContactZone(player, player.origin);
    setorigin(bv_ball, bv_hand_position + '0 0 40');
    bv_ball.velocity = '0 0 0';
    time = time + 0.4;
    BV_Animate(player);
    BV_Assert("set-lifts-on-last-step", player.weaponframe >= BV_ANIM_SET_LOAD + 6 &&
        player.weaponframe < BV_ANIM_SET_TOUCH && player.weaponframe == player.frame);
    time = time + 0.12;
    bv_ball.velocity = '0 0 -200';
    BV_Animate(player);
    BV_Assert("set-legs-drive-up-to-ball", player.bv_anim_clip == BV_ANIM_SET_TOUCH);
    player.velocity = '120 0 0';
    bv_ball.velocity = '120 0 -200';
    BV_Animate(player);
    BV_Assert("set-may-still-stop-under-the-ball", player.bv_anim_clip == BV_ANIM_SET_TOUCH);
    setorigin(bv_ball, bv_hand_position + '0 0 15');
    BV_Animate(player);
    BV_Assert("set-running-in-splits-the-step", player.bv_anim_clip == BV_ANIM_SET_TOUCH_SPLIT);
    player.velocity = '0 0 0';
    bv_ball.velocity = '0 0 -200';
    BV_Animate(player);
    BV_Assert("set-keeps-the-step-it-took", player.bv_anim_clip == BV_ANIM_SET_TOUCH_SPLIT);
    BV_Assert("set-split-dish-at-arrival", player.frame == BV_ANIM_SET_TOUCH_SPLIT + BV_ANIM_SET_TOUCH_SPLIT_COUNT - 1 &&
        player.frame == player.weaponframe);
    BV_ResetAnimation(player);

    setorigin(bv_ball, bv_hand_position + '0 0 10');
    bv_ball.velocity = '0 0 -200';
    player.bv_pass_lane = BV_LANE_FRONT;
    BV_Contact(player, bv_ball.origin);
    contact = time;
    BV_Animate(player);
    BV_Assert("set-contact-starts-release", player.bv_kind == BV_SET && player.frame == BV_ANIM_SET);
    BV_Assert("set-recovery-length-unchanged", player.bv_recover_until == contact + 0.28);
    time = contact + 0.11;
    BV_Animate(player);
    BV_Assert("set-push-on-first-blend", player.frame == BV_ANIM_SET + 2 && player.weaponframe == player.frame);
    time = contact + 0.34;
    BV_Animate(player);
    BV_Assert("set-reach-outlasts-recovery", time > player.bv_recover_until && player.bv_anim_clip == BV_ANIM_SET);
    player.v_angle_y = 180;
    BV_Animate(player);
    BV_Assert("set-finish-ignores-looking-around", player.bv_anim_clip == BV_ANIM_SET);
    player.v_angle_y = 0;
    time = contact + 0.4;
    player.velocity = '120 0 0';
    BV_Animate(player);
    player.velocity = '0 0 0';
    BV_Animate(player);
    BV_Assert("set-run-ends-the-finish-for-good", player.bv_anim_clip != BV_ANIM_SET);
    player.bv_finish_started = contact;
    BV_Animate(player);
    BV_BeginPreparation(player, 1);
    BV_Animate(player);
    BV_Assert("set-finish-yields-to-new-input", player.bv_anim_clip != BV_ANIM_SET);

    BV_PassTestBall(player, '0 0 40', '0 0 -200');
    BV_BeginPreparation(player, 2);
    player.v_angle_y = 180;
    time = time + 0.4;
    BV_ContactZone(player, player.origin);
    setorigin(bv_ball, bv_hand_position);
    BV_Contact(player, bv_ball.origin);
    BV_Animate(player);
    BV_Assert("set-behind-the-setter-uses-back-set", player.bv_kind == BV_SET && player.bv_anim_clip == BV_ANIM_BACK_SET);

    BV_PassTestBall(player, '0 0 40', '0 0 -200');
    BV_BeginPreparation(player, 2);
    time = time + 0.4;
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    BV_ContactZone(player, player.origin);
    player.bv_mode = 2;
    setorigin(bv_ball, bv_hand_position + '0 0 20');
    BV_Animate(player);
    BV_Assert("set-above-tape-still-loads-roll", player.bv_anim_clip == BV_ANIM_TAKEOFF ||
        player.bv_anim_clip == BV_ANIM_ATTACK_SWING);
    setorigin(bv_ball, bv_hand_position);
    BV_Animate(player);
    BV_Assert("set-below-tape-loads-both-hands", player.bv_anim_clip == BV_ANIM_SET_TOUCH);
    BV_Contact(player, bv_ball.origin);
    BV_Animate(player);
    BV_Assert("set-air-contact-starts-in-dish", player.frame == BV_ANIM_JUMP_SET && player.frame == player.weaponframe);
    time = time + 0.12;
    player.flags = player.flags | FL_ONGROUND;
    BV_Animate(player);
    BV_Assert("set-landing-keeps-jump-release", player.frame == BV_ANIM_JUMP_SET + 2 && player.frame == player.weaponframe);
    time = time + 0.2;
    BV_Animate(player);
    BV_Assert("set-jump-folds-after-recovery", player.bv_anim_clip == BV_ANIM_JUMP_SET && player.frame >= BV_ANIM_JUMP_SET + 7);

    match = bv_match; touches = bv_touches; team = bv_touch_team;
    BV_PassTestBall(player, '0 0 2', '0 0 -200');
    player.bv_kind = BV_PASS;
    player.bv_last_contact = time;
    player.bv_finish_started = time;
    player.bv_recover_until = time + 0.24;
    player.bv_preparing = 0;
    player.bv_pass_lane = BV_LANE_BUMP;
    BV_Animate(player);
    BV_Assert("set-forearm-second-ball-reaches-overhead", player.bv_anim_clip == BV_ANIM_BUMP_SET);
    bv_match = match; bv_touches = touches; bv_touch_team = team;
};

/* The last two steps count down to takeoff, the swing meets the ball, and the
 * left-foot landing plays once without delaying the next input.
 */
void(entity player) BV_RunAttackAnimationTests =
{
    local float contact;
    BV_PassTestBall(player, '0 0 180', '0 0 150');
    player.bv_mode = 3;
    player.velocity = '120 0 0';
    player.bv_anim_next = 0;
    BV_Animate(player);
    BV_Assert("attack-runs-with-free-arms-under-high-set", BV_TakeoffTime() > BV_ATTACK_APPROACH &&
        player.bv_anim_clip == BV_ANIM_RUN);
    bv_ball.velocity = '0 0 0';
    setorigin(bv_ball, player.origin + '17 0 0');
    bv_ball.origin_z = BV_ATTACK_HEIGHT + 0.5 * 313.92 * 0.7 * 0.7;
    BV_Animate(player);
    BV_Assert("attack-last-steps-start-before-takeoff", player.bv_anim_clip == BV_ANIM_APPROACH &&
        player.frame < BV_ANIM_APPROACH + BV_ANIM_APPROACH_COUNT * BV_ATTACK_LOADED);
    bv_ball.origin_z = BV_ATTACK_HEIGHT;
    BV_Animate(player);
    BV_Assert("attack-stays-loaded-until-the-jump", player.bv_anim_clip == BV_ANIM_APPROACH &&
        player.frame >= BV_ANIM_APPROACH + BV_ANIM_APPROACH_COUNT * 0.45 &&
        player.frame <= BV_ANIM_APPROACH + BV_ANIM_APPROACH_COUNT * BV_ATTACK_LOADED);

    player.flags = player.flags - (player.flags & FL_ONGROUND);
    player.velocity = '0 0 0';
    BV_Animate(player);
    BV_Assert("attack-jump-from-loaded-still-sweeps-the-arms", !player.bv_anim_swept);
    time = time + 0.3;
    setorigin(bv_ball, player.origin + '17 0 150');
    bv_ball.velocity = '0 0 -200';
    BV_Animate(player);
    BV_Assert("attack-holds-bow-while-ball-is-high", player.bv_anim_clip == BV_ANIM_ATTACK_LOAD);
    setorigin(bv_ball, player.origin + '17 0 86');
    BV_Animate(player);
    BV_Assert("attack-held-button-keeps-the-bow", player.bv_anim_clip == BV_ANIM_ATTACK_LOAD);
    player.bv_armed_until = time + 0.3;
    BV_Animate(player);
    BV_Assert("attack-swing-starts-before-contact", player.bv_anim_clip == BV_ANIM_ATTACK_SWING &&
        player.bv_recover_until <= time);
    setorigin(bv_ball, player.origin + '100 0 86');
    BV_Animate(player);
    BV_Assert("attack-does-not-swing-at-a-distant-ball", player.bv_anim_clip == BV_ANIM_ATTACK_LOAD);

    player.bv_depth = 0.5;
    player.bv_aim = '1 0 0';
    BV_Contact(player, player.origin + '18 0 64');
    contact = time;
    BV_Animate(player);
    BV_Assert("attack-contact-starts-follow-through", player.bv_kind == BV_SPIKE &&
        (player.bv_anim_clip == BV_ANIM_ATTACK_SWING || player.frame <= BV_ANIM_SPIKE + 3));
    // Hit straight out of the bow, the arm still travels its whole path first.
    time = contact + 0.05;
    BV_Animate(player);
    BV_Assert("attack-early-contact-catches-up-with-the-swing", player.bv_anim_clip == BV_ANIM_SPIKE);
    time = contact;
    BV_Assert("attack-recovery-length-unchanged", player.bv_recover_until == contact + 0.5);
    time = contact + 0.6;
    BV_Animate(player);
    BV_Assert("attack-holds-finish-until-landing", player.bv_anim_clip == BV_ANIM_SPIKE);
    player.flags = player.flags | FL_ONGROUND;
    BV_Animate(player);
    BV_Assert("attack-lands-on-the-left-foot", player.frame == BV_ANIM_ATTACK_LAND);
    player.velocity = '120 0 0';
    time = time + 0.1;
    BV_Animate(player);
    BV_Assert("attack-landing-shows-before-running-off", player.bv_anim_clip == BV_ANIM_ATTACK_LAND);
    time = time + 0.15;
    BV_Animate(player);
    BV_Assert("attack-landing-runs-off", player.bv_anim_clip == BV_ANIM_RUN);
    player.velocity = '0 0 0';
    BV_Animate(player);
    BV_Assert("attack-landing-plays-only-once", player.bv_anim_clip == BV_ANIM_READY);
    player.bv_anim_started = time;
    BV_Animate(player);
    BV_BeginPreparation(player, 1);
    BV_Animate(player);
    BV_Assert("attack-landing-yields-to-new-input", player.bv_anim_clip != BV_ANIM_ATTACK_LAND);

    // A hit off the sand uses the standing overhead swing, with no landing after it.
    time = time + 1;
    BV_BeginPreparation(player, 1);
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("attack-standing-hit-keeps-feet-down", player.bv_kind != BV_SPIKE ||
        player.bv_anim_clip == BV_ANIM_FLOAT_SERVE);
};

void(entity player, float kind, float clip) BV_CheckRunningFinish =
{
    local float last, phase;
    last = BV_ANIM_PASS_COUNT - 1;
    if (kind == BV_SET) last = BV_ANIM_SET_COUNT - 1;
    BV_PassTestBall(player, '0 0 0', '0 0 -170');
    player.bv_preparing = 0;
    player.bv_kind = kind;
    player.bv_finish_started = player.bv_last_contact = time;
    player.velocity = '110 0 0';
    BV_Animate(player);
    time = time + 0.2;
    BV_Animate(player);
    time = time + 0.1;
    BV_Animate(player);
    phase = (player.frame - clip) / last;
    BV_Assert("moving-finish-parts-before-stride", player.frame == player.weaponframe &&
        phase >= 0.66 && phase <= 0.78);
    player.velocity = '0 0 0';
    time = time + 0.12;
    BV_Animate(player);
    BV_Assert("braking-does-not-replay-finish", player.bv_anim_clip == BV_ANIM_READY &&
        !player.bv_finish_started);
};

void(entity player) BV_RunAnimationTests =
{
    local float saved_time, saved_frametime, first, phase, held;
    saved_time = time;
    saved_frametime = frametime;
    BV_TestReset(player);
    bv_ball_state = BV_IDLE;
    bv_holder = world;
    player.bv_preparing = 0;
    player.bv_armed_until = 0;
    player.bv_serve_contact = 0;
    player.bv_mode = 0;
    player.bv_match_hint = 0;
    player.bv_plan_kind = 0;
    player.bv_dive_until = 0;
    player.bv_recover_until = 0;
    BV_ResetAnimation(player);
    BV_Animate(player);
    BV_Assert("animation-idle-has-valid-body-and-hands", player.frame >= BV_ANIM_READY &&
        player.frame < BV_ANIM_READY + BV_ANIM_READY_COUNT && player.frame == player.weaponframe);
    player.velocity = '0 120 0';
    frametime = 0.02;
    BV_Animate(player);
    BV_Assert("animation-left-shuffle-follows-local-travel", player.bv_anim_clip == BV_ANIM_SHUFFLE_L);
    first = player.frame;
    player.velocity = '103 100 0';
    time = time + 0.02;
    BV_Animate(player);
    BV_Assert("small-diagonal-drift-keeps-shuffle", player.bv_anim_clip == BV_ANIM_SHUFFLE_L);
    player.velocity = '0 -120 0';
    BV_Animate(player);
    BV_Assert("animation-right-shuffle-follows-local-travel", player.bv_anim_clip == BV_ANIM_SHUFFLE_R);
    BV_Assert("gait-change-completes-current-blend", player.frame == first && player.weaponframe == first);
    time = time + 0.08;
    BV_Animate(player);
    BV_Assert("gait-change-on-next-beat", player.frame >= BV_ANIM_SHUFFLE_R &&
        player.frame < BV_ANIM_SPLIT_STEP && player.frame == player.weaponframe);
    player.velocity = '-120 0 0';
    BV_Animate(player);
    BV_Assert("animation-backpedal-keeps-facing-net", player.bv_anim_clip == BV_ANIM_BACKPEDAL);
    player.v_angle_y = 180;
    BV_Animate(player);
    BV_Assert("animation-opposite-side-footwork-mirrors", player.bv_anim_clip == BV_ANIM_RUN);
    player.velocity = '-90 0 0';
    BV_Animate(player);
    BV_Assert("animation-slower-run-settles-into-jog", player.bv_anim_clip == BV_ANIM_JOG);
    player.velocity = '-110 0 0';
    BV_Animate(player);
    BV_Assert("animation-jog-does-not-flicker-with-run", player.bv_anim_clip == BV_ANIM_JOG);
    player.velocity = '-160 0 0';
    BV_Animate(player);
    BV_Assert("animation-jog-opens-into-run", player.bv_anim_clip == BV_ANIM_RUN);
    player.v_angle_y = 0;
    player.velocity = '0 0 0';
    phase = player.bv_anim_phase;
    BV_Animate(player);
    BV_Assert("animation-stopping-preserves-stride-phase", player.bv_anim_phase == phase);
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    BV_Animate(player);
    time = time + 0.14;
    BV_Animate(player);
    BV_Assert("animation-free-jump-keeps-hands-down", player.weaponframe == BV_ANIM_READY);
    player.flags = player.flags | FL_ONGROUND;
    BV_Animate(player);

    BV_BeginPreparation(player, 2);
    time = time + 0.4;
    BV_Animate(player);
    BV_Assert("animation-no-ball-keeps-hands-down", player.frame == BV_ANIM_SET_LOAD + 4 &&
        player.weaponframe == player.frame);
    player.bv_preparing = 0;
    player.bv_kind = BV_SET;
    player.bv_last_contact = time;
    player.bv_recovery = 0.28;
    player.bv_recover_until = time + 0.28;
    BV_Animate(player);
    first = player.frame;
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("animation-set-contact-advances-follow-through", player.frame > first &&
        player.frame < BV_ANIM_SET + BV_ANIM_SET_COUNT);
    time = time + 0.4;
    BV_BeginPreparation(player, 1);
    player.bv_mode = 3;
    time = time + 0.4;
    BV_Animate(player);
    BV_Assert("animation-ground-attack-sweeps-both-arms-back", player.bv_anim_clip == BV_ANIM_APPROACH);
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    BV_Animate(player);
    BV_Assert("animation-jump-starts-at-takeoff", player.bv_anim_clip == BV_ANIM_TAKEOFF);
    time = time + 0.4;
    BV_Animate(player);
    BV_Assert("animation-airborne-attack-draws-bow-arm", player.bv_anim_clip == BV_ANIM_ATTACK_LOAD);
    player.bv_preparing = 0;
    player.bv_armed_until = 0;
    player.bv_dive_until = time + 0.48;
    BV_Animate(player);
    BV_Assert("animation-dive-uses-extended-frame-number", player.frame >= BV_ANIM_DIVE &&
        player.frame < BV_ANIM_DIVE + BV_ANIM_DIVE_COUNT && player.weaponframe > 255);
    time = time + 0.5;
    BV_Animate(player);
    BV_Assert("animation-dive-finish-plays-getup", player.bv_anim_clip == BV_ANIM_GETUP);
    BV_Assert("animation-loop-never-enters-adjacent-clip", BV_AnimationFrame(BV_ANIM_RUN,
        BV_ANIM_RUN_COUNT, 1, TRUE) == BV_ANIM_RUN);
    BV_Assert("animation-hold-clamps-to-clip-end", BV_AnimationFrame(BV_ANIM_SET_LOAD,
        BV_ANIM_SET_LOAD_COUNT, 100, FALSE) == BV_ANIM_SET_LOAD + BV_ANIM_SET_LOAD_COUNT - 1);

    BV_TestReset(player);
    BV_ResetAnimation(player);
    bv_ball_state = BV_LIVE;
    bv_holder = world;
    player.bv_dive_until = 0;
    BV_BeginPreparation(player, 1);
    BV_Assert("animation-stores-initial-swing-heading", player.bv_swing_aim == player.bv_aim);
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    player.bv_depth = -0.5;
    player.bv_aim = normalize('1 1 0');
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("animation-short-angled-contact-selects-cut", player.bv_kind == BV_SPIKE &&
        player.bv_anim_cut == 1 && player.bv_anim_clip == BV_ANIM_CUT);
    player.v_angle_y = 180;
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("animation-cut-persists-after-looking-away", player.bv_anim_clip == BV_ANIM_CUT);
    player.bv_swing_aim = '1 0 0';
    player.bv_aim = normalize('1 -1 0');
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("wrist-away-shares-body-and-hand-turn", player.bv_anim_cut == -1 &&
        player.bv_anim_clip == BV_ANIM_CUT_AWAY && player.weaponframe == player.frame);
    player.v_angle_y = 0;
    time = time + 0.14;
    BV_Animate(player);
    BV_Assert("wrist-away-keeps-thumb-down-after-turn", player.bv_anim_clip == BV_ANIM_CUT_AWAY &&
        player.frame >= BV_ANIM_CUT_AWAY + 7 && player.frame <= BV_ANIM_CUT_AWAY + 11 &&
        player.frame == player.weaponframe);
    // Mirroring the hitting arm reverses the shot lanes, not the thumb cue.
    player.bv_left_handed = TRUE;
    player.bv_swing_aim = '1 0 0';
    player.bv_aim = normalize('1 -1 0');
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("left-cut-turns-thumb-up", player.bv_anim_clip == BV_ANIM_CUT &&
        bv_display_frame == BV_ANIM_CUT && player.frame == player.weaponframe);
    player.bv_aim = normalize('1 1 0');
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("left-wrist-away-turns-thumb-down", player.bv_anim_clip == BV_ANIM_CUT_AWAY &&
        bv_display_frame == BV_ANIM_CUT_AWAY && player.frame == player.weaponframe);
    player.bv_left_handed = FALSE;
    player.bv_aim = '1 0 0';
    player.bv_sidespin = 1;
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("animation-spin-alone-keeps-straight-spike", !player.bv_anim_cut &&
        player.bv_anim_clip == BV_ANIM_SPIKE);
    player.bv_aim = normalize('1 1 0');
    player.bv_depth = 0.5;
    BV_Contact(player, player.origin + '18 0 64');
    BV_Animate(player);
    BV_Assert("animation-deep-angled-attack-keeps-spike", !player.bv_anim_cut &&
        player.bv_anim_clip == BV_ANIM_SPIKE);
    player.bv_aim = '1 0 0';
    player.bv_depth = 0;
    player.bv_charge = 1;
    player.velocity = '64 0 -44';
    BV_Contact(player, BV_StrikePalm(player));
    time = time + 0.29;
    BV_Animate(player);
    BV_Assert("drive-kicks-without-hand-brace", player.bv_scissor && !player.bv_brace_side &&
        player.bv_anim_clip == BV_ANIM_SCISSOR && player.frame == player.weaponframe);
    player.bv_action = 2;
    BV_Contact(player, player.origin + '6 -5 64');
    time = time + 0.10;
    BV_Animate(player);
    BV_Assert("soft-brush-stays-high", player.bv_kind == BV_ROLL && !player.bv_scissor &&
        bv_display_frame == BV_ANIM_ROLL && player.bv_anim_clip == BV_ANIM_ROLL &&
        player.frame > BV_ANIM_ROLL && player.frame == player.weaponframe);
    player.velocity = '0 0 0';
    player.bv_recover_until = 0;
    player.bv_preparing = 1;
    player.bv_serve_contact = TRUE;
    player.bv_serve_style = BV_FLOAT_SERVE;
    player.bv_prepare_started = time;
    BV_Animate(player);
    BV_Assert("animation-float-serve-loads-dedicated-palm", player.bv_anim_clip == BV_ANIM_FLOAT_LOAD);
    time = time + BV_ServeTime(player) - BV_SERVE_EARLY_MANUAL;
    BV_Animate(player);
    BV_Assert("animation-float-palm-blends-into-toss-apex",
        player.frame == BV_ANIM_FLOAT_LOAD + BV_ANIM_FLOAT_LOAD_COUNT - 1 && player.weaponframe == player.frame);
    player.bv_preparing = 0;
    player.bv_kind = BV_SERVE;
    player.bv_last_contact = time;
    player.bv_recovery = 0.45;
    player.bv_recover_until = time + 0.45;
    BV_Animate(player);
    BV_Assert("animation-float-contact-uses-firm-palm-follow-through", player.bv_anim_clip == BV_ANIM_FLOAT_SERVE);
    player.bv_recover_until = 0;
    player.bv_serve_style = BV_TOPSPIN_SERVE;
    player.bv_preparing = 1;
    player.bv_prepare_started = time;
    BV_Animate(player);
    BV_Assert("animation-topspin-toss-uses-hitting-hand", player.bv_anim_clip == BV_ANIM_JUMP_SERVE &&
        player.frame <= BV_ANIM_JUMP_SERVE + BV_JUMP_SERVE_RELEASE);
    // Legs stay loaded for as long as the server waits, then drive with the jump.
    held = player.flags;
    player.flags = player.flags | FL_ONGROUND;
    player.bv_anim_air = 0;
    time = time + 0.76;
    BV_Animate(player);
    BV_Assert("animation-topspin-stays-loaded-until-takeoff", player.bv_anim_clip == BV_ANIM_JUMP_SERVE &&
        player.frame == BV_ANIM_JUMP_SERVE + 15);
    player.flags = player.flags - FL_ONGROUND;
    BV_Animate(player);
    BV_Assert("animation-topspin-drives-from-the-load",
        player.frame >= BV_ANIM_JUMP_SERVE + 14 && player.frame <= BV_ANIM_JUMP_SERVE + 16);
    player.flags = held;
    time = time - 0.76;
    time = time + BV_ServeTime(player) - BV_SERVE_EARLY_MANUAL;
    BV_Animate(player);
    BV_Assert("animation-airborne-topspin-reaches-apex",
        player.frame == BV_ANIM_JUMP_SERVE + BV_ANIM_JUMP_SERVE_COUNT - 1 && player.weaponframe == player.frame);
    player.bv_serve_style = BV_FLOAT_SERVE;
    BV_RunPassAnimationTests(player);
    BV_RunSetAnimationTests(player);
    BV_RunAttackAnimationTests(player);
    BV_CheckRunningFinish(player, BV_PASS, BV_ANIM_PASS);
    BV_CheckRunningFinish(player, BV_SET, BV_ANIM_SET);
    time = saved_time;
    frametime = saved_frametime;
    BV_TestReset(player);
};
