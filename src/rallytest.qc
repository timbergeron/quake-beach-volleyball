// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
// Exercise the same planners, animation sampler and ball steps as live play.
void(entity actor, float step) BV_CheckSandStride =
{
    local vector previous, change, offset;
    local float i, peak, worst, first, stopped;
    frametime = step;
    BV_ResetActor(actor, '180 0 24');
    actor.bv_goal = '120 0 24';
    i = peak = worst = first = stopped = 0;
    while (i * step < 1)
    {
        previous = actor.velocity;
        time = time + step;
        BV_MoveBot(actor);
        change = actor.velocity - previous;
        change_z = 0;
        if (!i) first = -actor.velocity_x;
        if (-actor.velocity_x > peak) peak = -actor.velocity_x;
        if (vlen(change) > worst) worst = vlen(change);
        if (peak > 70 && !actor.velocity_x) stopped = TRUE;
        i = i + 1;
    }
    BV_Assert("sand-accelerates-and-brakes", first > 0 && first < peak &&
        worst <= 1650 * step + 3 && stopped && vlen(actor.bv_goal - actor.origin) <= 2.1);
    actor.bv_goal = '60 0 24';
    actor.velocity = '120 0 0';
    BV_MoveBot(actor);
    BV_Assert("reversal-keeps-momentum", actor.velocity_x > 0 && actor.velocity_x < 120);
    BV_ResetActor(actor, '120 0 24');
    actor.bv_goal = actor.origin;
    bv_intercept_time = BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800) + 0.25;
    offset = BV_ApproachOffset(actor, 1);
    BV_Assert("plant-never-backs-away", offset_x == 0);
    actor.v_angle_y = 0;
    BV_AnimateFootwork(actor, '120 0 0');
    BV_Assert("stride-follows-turning-body", actor.bv_anim_clip == BV_ANIM_BACKPEDAL);
    actor.bv_arrival_at = time + 0.5;
    actor.bv_goal = '175 0 24';
    actor.bv_preparing = 2;
    actor.bv_action = 2;
    actor.velocity = '110 0 0';
    BV_Animate(actor);
    BV_Assert("setter-steps-until-gather", actor.bv_anim_clip == BV_ANIM_BACKPEDAL &&
        !BV_ChasingBall(actor, '0 0 0'));
    actor.bv_arrival_at = time + 0.2;
    BV_Assert("final-step-allows-touch", !BV_ChasingBall(actor, actor.velocity));
};

void(entity actor, float step) BV_CheckStrike =
{
    local vector palm, start;
    local float fraction, yaw;
    frametime = step;
    BV_ResetActor(actor, '80 0 44');
    actor.flags = actor.flags - (actor.flags & FL_ONGROUND);
    actor.bv_preparing = TRUE;
    actor.bv_plan_kind = BV_SPIKE;
    actor.bv_action = 1;
    actor.bv_prepare_started = time - 1;
    actor.velocity_z = 20;
    palm = BV_StrikePalm(actor);
    bv_ball.velocity = '0 0 -270';
    // Clear of the fingertips by 1.15 units.
    start = palm + '0 0 8.7';
    setorigin(bv_ball, start);
    BV_Assert("descending-set-waits-for-fingers", !BV_TryContacts(start, start - '0 0 0.5'));
    fraction = BV_PalmSweep(actor, start, start + bv_ball.velocity * step);
    BV_Assert("moving-palm-sweeps-first-entry", fraction > 0 && fraction < 1 &&
        fabs(fraction * step * 270 - 1.15) < 0.18);
    BV_Assert("wide-set-misses-palm", BV_PalmSweep(actor, palm + '0 9 12', palm + '0 9 -12') < 0);
    actor.bv_preparing = FALSE;
    BV_Assert("manual-release-keeps-slight-edge-tolerance", BV_PalmSweep(actor,
        palm + '0 5.5 2', palm + '0 5.5 -2') >= 0);
    BV_Assert("manual-edge-does-not-extend-forward", BV_PalmSweep(actor,
        palm + BV_Heading(actor.angles_y) * 5.5 + '0 0 2',
        palm + BV_Heading(actor.angles_y) * 5.5 - '0 0 2') < 0);
    actor.bv_kind = BV_SPIKE;
    actor.bv_last_contact = time;
    actor.bv_recover_until = time + 0.4;
    bv_touch_team = 1;
    bv_touches = 3;
    setorigin(bv_ball, '160 12 108');
    BV_PlanBot(actor, 1, TRUE);
    BV_Assert("airborne-hitter-holds-net-facing", actor.v_angle_y == 180 && actor.bv_goal == actor.origin);
    yaw = actor.angles_y;
    actor.v_angle_y = 5;
    BV_MoveBot(actor);
    BV_Assert("turn-limited-through-landing", fabs(BV_AngleDelta(actor.angles_y, yaw)) <= 481 * step &&
        actor.angles_y < yaw);
};

void(entity actor, float step, float sign, float slide, float rise) BV_CheckSlide =
{
    local vector direction, before;
    local float i, braced;
    frametime = step;
    BV_ResetActor(actor, '110 0 24');
    direction = BV_Heading(actor.v_angle_y + sign * 90);
    BV_SetDiveDirection(actor, direction);
    actor.bv_goal = actor.origin + direction * 120;
    actor.bv_dive_until = time + 0.48;
    actor.bv_dive_ready = time + 1.15;
    time = time + 0.24;
    BV_MoveBot(actor);
    BV_ContactZone(actor, actor.origin);
    BV_Assert("side-slide-keeps-chest-open", actor.bv_anim_clip == slide &&
        actor.weaponframe == actor.frame && (bv_hand_position - actor.origin) * direction > 16 &&
        actor.angles_y == 180);
    time = time + 0.22;
    BV_MoveBot(actor);
    BV_Assert("hip-slide-brakes-before-brace", vlen(actor.velocity) < 45 &&
        actor.frame == actor.bv_spill &&
        ((sign > 0 && actor.bv_spill == BV_ANIM_SPILL_L) || (sign < 0 && actor.bv_spill == BV_ANIM_SPILL_R)));
    before = actor.origin;
    i = 0;
    braced = FALSE;
    while (i * step < 0.26)
    {
        time = time + step;
        BV_MoveBot(actor);
        // First quarter through midpoint of the recovery, at either sample rate.
        if (actor.frame >= rise + floor((BV_ANIM_RISE_L_COUNT - 1) * 0.25) &&
            actor.frame <= rise + floor((BV_ANIM_RISE_L_COUNT - 1) * 0.5)) braced = TRUE;
        i = i + 1;
    }
    BV_Assert("missed-slide-braces-before-running", braced && !actor.bv_preparing &&
        actor.bv_recover_until > time && vlen(actor.origin - before) < 1);
    time = actor.bv_dive_ready + 0.02;
    BV_MoveBot(actor);
    BV_Assert("rise-releases-steering-and-contact", actor.bv_anim_clip != rise &&
        vlen(actor.velocity) > 75 && time >= actor.bv_recover_until);
};

void(entity player, float delay) BV_CheckBlockLoad =
{
    local float i, dip, guard;
    BV_ResetActor(player, '-22 0 24');
    player.bv_blocking = TRUE;
    player.bv_block_jump_at = time + delay;
    bv_touches = 2;
    i = 0;
    dip = 0;
    guard = 0;
    while (i * 0.02 < delay)
    {
        BV_Animate(player);
        if (!dip && player.frame >= BV_ANIM_BLOCK_LOAD + 2 && player.frame <= BV_ANIM_BLOCK_LOAD + 4)
            dip = time;
        if (!guard && player.frame == BV_ANIM_BLOCK_LOAD + BV_ANIM_BLOCK_LOAD_COUNT - 1)
            guard = time;
        time = time + 0.02;
        i = i + 1;
    }
    BV_Assert("block-dip-follows-set-clock", dip && player.bv_block_jump_at - dip < 0.31 &&
        player.bv_block_jump_at - dip > 0.1 && (!guard || guard > dip));
    BV_Assert("no-early-held-high-guard", player.frame >= BV_ANIM_BLOCK_LOAD + 6 &&
        (!guard || player.bv_block_jump_at - guard < 0.1));
    BV_ResetBlock(player);
};

void(entity player) BV_CheckSeam =
{
    local entity a, b, caller;
    local vector before;
    bv_serving_team = -1;
    BV_MatchServe();
    BV_MatchContact(player);
    bv_serve_pending = FALSE;
    bv_holder = world;
    bv_ball_state = BV_LIVE;
    a = bv_opponent1; b = bv_opponent2;
    setorigin(bv_ball, '15 0 104');
    bv_ball.velocity = '180 0 0';
    bv_intercept = '175 0 44';
    bv_intercept_time = 0.9;
    BV_PlanBot(a, 1, FALSE);
    BV_PlanBot(b, 1, FALSE);
    caller = bv_seam_owner;
    BV_Assert("both-close-on-middle-serve", caller != world && a.bv_goal_y > -45 &&
        b.bv_goal_y < 45 && a.bv_preparing != b.bv_preparing);
    time = time + 0.25;
    bv_intercept_y = 9;
    BV_PlanBot(a, 1, FALSE);
    BV_PlanBot(b, 1, FALSE);
    BV_Assert("seam-call-stays-single-and-separated", bv_away_receiver == caller &&
        caller.bv_preparing && a.bv_preparing != b.bv_preparing &&
        fabs(a.bv_goal_x - b.bv_goal_x) > 60);
    BV_MatchContact(caller);
    BV_Assert("seam-call-clears-on-pass", bv_seam_owner == world && bv_touches == 1);
    bv_serving_team = 1;
    bv_home_score = 1;
    BV_MatchServe();
    BV_Assert("serve-rotation-includes-middle", bv_server.bv_shot_target_y == 0);
    before = player.origin;
    BV_MatchContact(bv_server);
    bv_intercept = '-175 0 44';
    BV_PlanBot(bv_partner, -1, FALSE);
    BV_Assert("seam-read-does-not-steer-human", player.origin == before &&
        player.velocity == '0 0 0' && !player.bv_preparing);
    bv_home_score = 0;
};

void(entity player, vector incoming) BV_CheckCover =
{
    local entity setter;
    local vector pocket;
    local float i;
    BV_BlockTestRally(player);
    bv_touches = 2;
    setter = bv_opponent2;
    bv_touch_actor = setter;
    bv_intercept = '65 16 98';
    bv_intercept_time = 0.6;
    BV_PlanBot(setter, 1, FALSE);
    pocket = setter.bv_goal;
    BV_Assert("setter-covers-inside-blocked-lane", setter.bv_covering && pocket_x > 95 &&
        pocket_x < 120 && pocket_y < -15 && !setter.bv_preparing);
    setorigin(setter, pocket);
    BV_Animate(setter);
    BV_Assert("cover-ready-low", setter.bv_anim_clip == BV_ANIM_RECEIVE_READ);
    bv_touches = 3;
    bv_touch_actor = bv_opponent1;
    bv_touch_actor.bv_last_contact = time;
    bv_touch_actor.flags = bv_touch_actor.flags - (bv_touch_actor.flags & FL_ONGROUND);
    BV_PlanBot(setter, 1, FALSE);
    BV_Assert("cover-clears-landing-lane", setter.bv_covering && setter.bv_goal == pocket);
    bv_touch_actor.flags = bv_touch_actor.flags | FL_ONGROUND;
    bv_touches = 2;
    bv_touch_actor = setter;
    setorigin(player, '-22 90 44');
    BV_PlanBot(setter, 1, FALSE);
    BV_Assert("clean-lane-releases-cover", !setter.bv_covering && setter.bv_goal_x == 124);
    setorigin(player, '-22 0 44');
    bv_touches = 3;
    bv_touch_actor = bv_opponent1;
    bv_opponent1.bv_recover_until = time + 0.5;
    // An outside palm rebounds into cover. A two-hand roof falls short.
    BV_Assert("single-palm-returns-to-cover", BV_FindBlock('30 -5 94', '-30 -5 94') && bv_block_hand);
    BV_BlockContact(incoming);
    BV_PlanBot(setter, 1, TRUE);
    BV_Assert("rebound-reassigns-cover-to-dig", bv_away_receiver == setter &&
        setter.bv_preparing && setter.bv_plan_kind == BV_PASS);
    // Let the reflected ball fly all the way to the covering player's
    // platform. Use real bot movement and the normal armed-contact gate.
    frametime = 2 * BV_STEP;
    i = 0;
    while (i < 55 && bv_touch_was_block && bv_ball_state == BV_LIVE)
    {
        time = time + frametime;
        if (i == floor(i / 5) * 5) BV_PlanBot(setter, 1, TRUE);
        BV_MoveBot(setter);
        BV_BallStep(BV_STEP);
        if (bv_touch_was_block) BV_BallStep(BV_STEP);
        i = i + 1;
    }
    BV_Assert("covered-rebound-is-legal-first-touch", bv_touch_actor == setter &&
        setter.bv_kind == BV_PASS && bv_touches == 1 && bv_match_phase == BV_MATCH_RALLY);
};

void(entity player) BV_CheckSand =
{
    local vector impact, angles_before;
    local float score, i, old_accumulator;
    BV_BlockTestRally(player);
    old_accumulator = bv_accumulator;
    bv_accumulator = 0;
    score = bv_home_score;
    setorigin(bv_ball, '252 0 4');
    bv_ball.velocity = '330 0 -220';
    BV_BallStep(BV_STEP);
    impact = bv_ball.origin;
    angles_before = bv_ball.angles;
    BV_Assert("sand-scores-at-first-impact", BV_InCourt(impact) && bv_home_score == score + 1 &&
        bv_ball_state == BV_DEAD && bv_ball.velocity == '0 0 0' && bv_ball_spin == '0 0 0');
    frametime = 0.1;
    BV_UpdateBall();
    BV_Assert("dead-ball-bounces-beyond-line", bv_ball.origin_x > BV_HALF_LENGTH &&
        bv_ball.origin_z > BV_RADIUS + 1 && bv_ball.angles != angles_before &&
        bv_ball_position == impact && !BV_MatchEligible(player, bv_ball.origin));
    i = 0;
    while (i < 3) { BV_UpdateBall(); i = i + 1; }
    BV_Assert("rolling-sand-friction", bv_ball.origin_z == BV_RADIUS && bv_sand_velocity_x > 0 &&
        bv_sand_velocity_x < 60 && bv_sand_velocity_z == 0);
    while (i < 11) { BV_UpdateBall(); i = i + 1; }
    angles_before = bv_ball.angles;
    BV_UpdateBall();
    BV_Assert("roll-stops-without-rescore", bv_sand_velocity == '0 0 0' &&
        bv_ball.angles == angles_before && bv_home_score == score + 1 && bv_ball_position == impact &&
        bv_point_reason == BV_RESULT_IN);
    BV_MatchServe();
    BV_Assert("serve-clears-dead-ball", bv_sand_impact == '0 0 0' && bv_ball_state == BV_HELD);
    bv_accumulator = old_accumulator;
};

// Check the same pocket positions against both decoded meshes in
// test_motion_contract.py. Deliberately move and turn through the set.
void(entity player, float lane) BV_CheckSetPocket =
{
    local vector entry, dish, view, launch, spin, flight;
    local float model, start;
    BV_PassTestBall(player, '0 0 40', '0 0 -170');
    BV_BeginPreparation(player, 2);
    time = time + 0.4;
    player.bv_mode = 2;
    player.angles_y = 0;
    if (lane == BV_LANE_BACK) player.bv_aim = '-1 0 0';
    if (lane == BV_LANE_LOW) player.bv_anim_clip = BV_ANIM_SET_TOUCH_SPLIT;
    if (lane == BV_LANE_JUMP) player.flags = player.flags - (player.flags & FL_ONGROUND);
    entry = player.origin + '17 0 45';
    setorigin(bv_ball, entry);
    model = bv_ball.modelindex;
    start = time;
    BV_Contact(player, entry);
    launch = bv_ball.velocity;
    spin = bv_ball_spin;
    BV_DrawContact();
    BV_Assert("only-one-set-ball-per-camera", bv_display_actor == player && bv_display_lane == lane &&
        !bv_ball.modelindex && bv_display_world.modelindex == model && bv_display_view.modelindex == model &&
        bv_display_view.viewmodelforclient == player && bv_display_world.nodrawtoclient == player &&
        bv_display_world.origin == entry);
    time = start + 0.095;
    player.angles_y = 90;
    player.v_angle = '-37 90 0';
    setorigin(player, player.origin + '0 3 0');
    BV_DrawContact();
    dish = '0 7.95 33.28';
    view = '13.11 0 -1.03';
    if (lane == BV_LANE_LOW) { dish = '0 9.5 29.38'; view = '14.44 0 -1.62'; }
    BV_Assert("set-seats-between-thumb-pads", vlen(bv_display_world.origin - player.origin - dish) < 0.01 &&
        vlen(BV_SetPocket(lane, TRUE, 0) - view) < 0.01 && fabs(bv_display_view.origin_z - view_z) < 0.01 &&
        bv_display_view.frame == 6 && bv_display_world.frame == 6);
    time = start + 0.13;
    BV_DrawContact();
    BV_Assert("set-lifts-with-opening-fingers", bv_display_view.origin_z > view_z + 1 &&
        bv_display_world.origin_z > player.origin_z + dish_z + 4 && !bv_display_view.frame && !bv_display_world.frame);
    BV_Assert("set-push-follows-selected-lane",
        (lane == BV_LANE_BACK && bv_display_world.origin_y < player.origin_y + dish_y) ||
        (lane != BV_LANE_BACK && bv_display_world.origin_y > player.origin_y + dish_y));
    BV_Assert("set-display-preserves-live-shot", bv_ball.origin == entry && bv_ball.velocity == launch &&
        bv_ball_spin == spin && player.bv_contact_latched && player.bv_recover_until == start + 0.28);
    flight = entry + launch * 0.30;
    setorigin(bv_ball, flight);
    time = start + 0.319;
    BV_DrawContact();
    BV_Assert("set-rejoins-flight-continuously", vlen(bv_display_world.origin - flight) < 0.02);
    time = start + 0.321;
    BV_DrawContact();
    BV_Assert("set-restores-round-ball", bv_display_actor == world && bv_ball.modelindex == model &&
        !bv_display_world.modelindex && !bv_display_view.modelindex && bv_ball.origin == flight);
    player.angles_y = 0;
};

// The runner checks these actual centers against the decoded IQM meshes.
void(float pose, float view) BV_ReportRebound =
{
    local vector center;
    center = BV_ReboundPoint(pose, view);
    dprint("BEACH REBOUND ", ftos(pose), " ", ftos(view), " ");
    dprint(ftos(center_x), " ", ftos(center_y), " ", ftos(center_z), "\n");
};

// Verify the visual contact on a turning player independently of the
// launch calculation. A pass must rebound without a set's held extension.
void(entity player, float kind, float lane, float pose) BV_CheckRebound =
{
    local vector contact, target, view, flight;
    local float start, swung;
    swung = (pose == BV_ANIM_SPIKE || pose == BV_ANIM_CUT || pose == BV_ANIM_CUT_AWAY || pose == BV_ANIM_ROLL);
    BV_ReportRebound(pose, FALSE);
    BV_ReportRebound(pose, TRUE);
    BV_PassTestBall(player, '0 0 0', '0 0 -170');
    start = time;
    player.bv_last_contact = time;
    player.bv_kind = kind;
    player.bv_swing_lag = 0;
    player.bv_anim_cut = 0;
    if (pose == BV_ANIM_CUT) player.bv_anim_cut = 1;
    if (pose == BV_ANIM_CUT_AWAY) player.bv_anim_cut = -1;
    player.bv_pass_lane = lane;
    if (pose != BV_ANIM_FLOAT_SERVE)
        player.flags = player.flags - (player.flags & FL_ONGROUND);
    player.bv_serve_style = BV_FLOAT_SERVE;
    if (pose == BV_ANIM_SPIKE) player.bv_serve_style = BV_TOPSPIN_SERVE;
    bv_last_player = player;
    contact = bv_ball.origin;
    BV_BeginContactDisplay(player, contact);
    player.angles_y = 90;
    player.v_angle = '-18 90 0';
    flight = contact + '0 22 15';
    setorigin(bv_ball, flight);
    time = start + 0.095;
    if (kind == BV_SERVE && !swung)
    {
        time = start;
        setorigin(bv_ball, contact);
    }
    if (kind == BV_SPIKE) time = start + 0.045;
    if (swung) time = start + 0.017;
    BV_DrawContact();
    target = BV_ReboundPoint(pose, FALSE);
    target = player.origin + '0 1 0' * target_x - '1 0 0' * target_y + '0 0 1' * target_z;
    view = BV_ReboundPoint(pose, TRUE);
    BV_Assert("rebound-fits-both-views", bv_display_frame == pose &&
        vlen(bv_display_world.origin - target) < 0.01 && !bv_display_world.frame &&
        fabs(bv_display_view.origin_y - view_y) < 0.01 && fabs(bv_display_view.origin_z - view_z) < 0.01 &&
        bv_display_view.viewmodelforclient == player && bv_display_world.nodrawtoclient == player);
    setorigin(bv_ball, flight);
    time = start + 0.12;
    if (kind == BV_SPIKE) time = start + 0.065;
    if (swung) time = start + 0.03;
    BV_DrawContact();
    BV_Assert("rebound-leaves-without-hold", vlen(bv_display_world.origin - target) > 1 &&
        bv_ball.origin == flight && bv_ball.velocity == '0 0 -170');
    time = start + 0.211;
    BV_DrawContact();
    BV_Assert("rebound-restores-one-ball", bv_display_actor == world && bv_ball.modelindex &&
        !bv_display_world.modelindex && !bv_display_view.modelindex && bv_ball.origin == flight);
};

void(entity player) BV_RunRallyTests =
{
    local float saved, step;
    saved = time;
    step = frametime;
    BV_CheckSetPocket(player, BV_LANE_FRONT);
    BV_CheckSetPocket(player, BV_LANE_LOW);
    BV_CheckSetPocket(player, BV_LANE_BACK);
    BV_CheckSetPocket(player, BV_LANE_JUMP);
    BV_PassTestBall(player, '0 0 40', '0 0 -170');
    BV_BeginPreparation(player, 2);
    BV_Contact(player, bv_ball.origin);
    BV_ReadyServe(player);
    BV_Assert("new-serve-cancels-set-display", bv_display_actor == world && bv_ball.modelindex &&
        !bv_display_world.modelindex && !bv_display_view.modelindex);
    BV_PassTestBall(player, '0 0 0', '0 0 -170');
    BV_Contact(player, bv_ball.origin);
    BV_Assert("forearm-pass-keeps-free-ball", player.bv_kind == BV_PASS && bv_display_actor == player &&
        bv_display_frame == BV_ANIM_PASS && bv_ball.velocity_z > 0 && bv_ball_state == BV_LIVE &&
        bv_display_world.solid == SOLID_NOT && bv_display_view.solid == SOLID_NOT);
    BV_CheckRebound(player, BV_PASS, BV_LANE_FRONT, BV_ANIM_PASS);
    BV_CheckRebound(player, BV_PASS, BV_LANE_LEFT, BV_ANIM_PASS_L);
    BV_CheckRebound(player, BV_PASS, BV_LANE_RIGHT, BV_ANIM_PASS_R);
    BV_CheckRebound(player, BV_PASS, BV_LANE_LOW, BV_ANIM_PASS_LOW);
    BV_CheckRebound(player, BV_PASS, BV_LANE_BUMP, BV_ANIM_BUMP_SET);
    BV_CheckRebound(player, BV_SERVE, 0, BV_ANIM_FLOAT_SERVE);
    BV_CheckRebound(player, BV_SERVE, 0, BV_ANIM_SPIKE);
    BV_CheckRebound(player, BV_SPIKE, 0, BV_ANIM_SPIKE);
    BV_CheckRebound(player, BV_SPIKE, 0, BV_ANIM_FLOAT_SERVE);
    BV_CheckRebound(player, BV_SPIKE, 0, BV_ANIM_CUT);
    BV_CheckRebound(player, BV_SPIKE, 0, BV_ANIM_CUT_AWAY);
    BV_CheckRebound(player, BV_ROLL, 0, BV_ANIM_ROLL);
    player.angles_y = 0;
    player.bv_anim_cut = 0;
    BV_Assert("pressure-tracks-rotated-cover", BV_SetCap('1 0 0') == 1 && BV_SetCap('-1 0 0') == 2 &&
        BV_SetCap('0 1 0') == 3 && BV_SetCap('0 -1 0') == 4 && BV_SetCap('0 0 1') == 5);
    BV_TestReset(player);
    BV_StartMatch(player);
    BV_BlockTestRally(player);
    BV_CheckSandStride(bv_opponent1, 0.02);
    BV_CheckSandStride(bv_opponent1, 0.01);
    BV_BlockTestRally(player);
    BV_CheckStrike(bv_opponent1, 0.02);
    BV_CheckStrike(bv_opponent1, 0.01);
    BV_CheckSlide(bv_opponent2, 0.02, 1, BV_ANIM_SLIDE_L, BV_ANIM_RISE_L);
    BV_CheckSlide(bv_opponent2, 0.01, -1, BV_ANIM_SLIDE_R, BV_ANIM_RISE_R);
    BV_CheckBlockLoad(bv_partner, 0.52);
    BV_CheckBlockLoad(bv_partner, 1.14);
    BV_CheckSeam(player);
    BV_CheckCover(player, '-500 0 -20');
    BV_CheckCover(player, '-320 0 -50');
    BV_CheckSand(player);
    BV_StopMatch();
    frametime = step;
    time = saved;
    BV_TestReset(player);
};
