// SPDX-License-Identifier: GPL-2.0-or-later
// Check the complete handoff from steering to contact to recovery.
void(entity player, float step) BV_CheckFloatPath =
{
    local vector palm, previous, camera;
    local float i, continuous;
    BV_TestReset(player);
    player.bv_assisted = FALSE;
    player.bv_serve_style = BV_FLOAT_SERVE;
    player.angles_y = 0;
    player.bv_arc = 0.35;
    bv_accumulator = 0;
    frametime = step;
    BV_BeginPreparation(player, 1);
    i = 0;
    while (i < 0.44)
    {
        time = time + step;
        BV_UpdateBall();
        BV_Animate(player);
        i = i + step;
    }
    palm = BV_ReboundPoint(BV_ANIM_FLOAT_SERVE, FALSE);
    if (player.bv_left_handed) palm_y = -palm_y;
    palm = player.origin + palm;
    BV_Assert("float-toss-arrives-over-palm", vlen(bv_ball.origin - palm) < 1.5);
    BV_Release(player);
    time = time + step;
    BV_UpdateBall();
    BV_Animate(player);
    previous = bv_display_world.origin;
    camera = bv_display_view.origin;
    BV_Assert("float-hits-both-palms-at-launch", player.bv_kind == BV_SERVE &&
        player.bv_anim_clip == BV_ANIM_FLOAT_SERVE && vlen(previous - palm) < 0.1 &&
        vlen(camera - BV_ViewContactPoint(0)) < 0.1 && bv_ball.velocity_x > 400);
    continuous = TRUE;
    i = 0;
    while (i < 0.16)
    {
        time = time + step;
        BV_UpdateBall();
        if (bv_display_world.origin_x <= previous_x || bv_display_world.origin_z < previous_z ||
            bv_display_view.origin_x <= camera_x || vlen(bv_ball.origin - bv_display_world.origin) > 11)
            continuous = FALSE;
        previous = bv_display_world.origin;
        camera = bv_display_view.origin;
        i = i + step;
    }
    BV_Assert("float-flies-forward-from-palm", continuous && vlen(previous - bv_ball.origin) < 0.01);
};

void(entity player, float gravity) BV_CheckFloatApex =
{
    local float elapsed, previous, rising;
    BV_TestReset(player);
    player.bv_serve_style = BV_FLOAT_SERVE;
    autocvar_bv_gravity = gravity;
    BV_BeginPreparation(player, 1);
    rising = TRUE;
    elapsed = 0;
    while (bv_toss_actor != world && elapsed < 2)
    {
        previous = bv_ball.origin_z;
        BV_BallStep(BV_STEP);
        if (bv_ball.origin_z < previous - 0.01) rising = FALSE;
        elapsed = elapsed + BV_STEP;
    }
    BV_Assert("gravity-keeps-float-toss-in-reach", rising && bv_toss_actor == world &&
        vlen(bv_ball.origin - player.origin - BV_ReboundPoint(BV_ANIM_FLOAT_SERVE, FALSE)) < 0.1);
};

void(entity player, float gravity) BV_CheckHighToss =
{
    local vector palm;
    local float crest, turns, speed;
    BV_TestReset(player);
    autocvar_bv_gravity = gravity;
    player.bv_serve_style = BV_TOPSPIN_SERVE;
    player.bv_assisted = FALSE;
    BV_BeginPreparation(player, 1);
    palm = BV_ReboundPoint(BV_ANIM_SPIKE, FALSE);
    palm_y = palm_y * BV_HandSign(player);
    palm = player.origin + palm + '0 0 1' * BV_JUMP_HEIGHT;
    crest = turns = 0;
    while (bv_toss_actor != world && bv_live_time < 2.2)
    {
        speed = bv_ball.velocity_z;
        BV_BallStep(BV_STEP);
        if (bv_ball.origin_z > crest) crest = bv_ball.origin_z;
        if (speed > 0 && bv_ball.velocity_z <= 0) turns = turns + 1;
    }
    BV_Assert("one-crest-above-hitting-hand", turns == 1 && crest > palm_z + 18);
    BV_Assert("gravity-keeps-jump-serve-in-reach", bv_toss_actor == world &&
        bv_ball.velocity_z < 0 && fabs(bv_live_time - BV_ServeTime(player)) < BV_STEP &&
        vlen(bv_ball.origin - palm) < 2);
};

void(entity player, float step, float shank) BV_CheckMovingSet =
{
    local entity setter;
    local float i, plan, gather, window, knee, compressed, first_step, second_step;
    local vector entry, offset;
    bv_serving_team = -1;
    BV_MatchServe();
    bv_ball_state = BV_LIVE;
    bv_match_phase = BV_MATCH_RALLY;
    bv_holder = world;
    bv_touch_team = -1;
    bv_touches = 1;
    bv_touch_actor = bv_last_player = player;
    setter = bv_partner;
    BV_ResetActor(setter, '-105 65 24');
    setorigin(bv_ball, '-84 0 138');
    bv_ball.velocity = '0 0 0';
    if (shank)
    {
        setorigin(bv_ball, '-138 65 126');
        bv_ball.velocity = '-92 0 0';
    }
    bv_accumulator = 0;
    frametime = step;
    i = plan = gather = window = first_step = second_step = 0;
    while (i < 1.2 && bv_last_player == player && bv_ball_state == BV_LIVE)
    {
        if (i + 0.0001 >= plan)
        {
            BV_PlanBot(setter, -1, TRUE);
            plan = plan + 0.08;
        }
        BV_MoveBot(setter);
        if (setter.bv_anim_clip == BV_ANIM_SET_LOAD)
        {
            if (vlen(setter.velocity) > 30) gather = 1;
            if (setter.frame <= BV_ANIM_SET_LOAD + 3) first_step = TRUE;
            if (first_step && setter.frame >= BV_ANIM_SET_LOAD + 5) second_step = TRUE;
        }
        if (setter.bv_anim_clip == BV_ANIM_SET_TOUCH || setter.bv_anim_clip == BV_ANIM_SET_TOUCH_SPLIT)
            window = 1;
        BV_UpdateBall();
        time = time + step;
        i = i + step;
    }
    entry = bv_display_entry;
    BV_Animate(setter);
    if (shank)
    {
        BV_Assert("retreating-platform-returns-high", bv_touch_actor == setter && bv_touches == 2 &&
            setter.frame == BV_ANIM_CHASE_BUMP && bv_display_frame == setter.frame &&
            setter.bv_kind == BV_PASS && bv_ball.velocity_x > 35 && bv_ball.velocity_z > 160);
        BV_PredictFlight(bv_ball.origin, bv_ball.velocity, bv_ball_spin, 0, 0);
        BV_Assert("bump-set-stays-in-hitting-lane", bv_landing_x < 0 && bv_landing_x > -145 && BV_InCourt(bv_landing));
        time = time + 0.11;
        BV_Animate(setter);
        knee = setter.frame;
        time = time + 0.12;
        BV_Animate(setter);
        BV_Assert("knee-lift-before-turn", knee == BV_ANIM_CHASE_BUMP + 1 && setter.frame == knee + 1);
        time = time + 0.12;
        setter.velocity = '-82 0 0';
        BV_Animate(setter);
        BV_Assert("running-bump-opens-before-stride", setter.frame == BV_ANIM_CHASE_BUMP + 3 &&
            setter.weaponframe == setter.frame);
        time = time + 0.23;
        BV_Animate(setter);
        BV_Assert("running-bump-returns-to-footwork", setter.bv_anim_clip != BV_ANIM_CHASE_BUMP);
        return;
    }
    BV_Assert("setter-adjusts-both-feet", first_step && second_step && window);
    BV_Assert("moving-gather-before-dish", gather && window && bv_touch_actor == setter &&
        bv_touches == 2 && setter.bv_kind == BV_SET && bv_display_kind == BV_SET);
    i = 0;
    compressed = FALSE;
    while (i < 0.09)
    {
        BV_MoveBot(setter);
        BV_UpdateBall();
        if (time - setter.bv_last_contact > 0.075 && bv_display_world.frame) compressed = TRUE;
        i = i + step;
        time = time + step;
    }
    offset = bv_display_world.origin - entry;
    offset_z = 0;
    BV_Assert("moving-dish-no-sideways-snap", vlen(offset) < 6 && compressed &&
        bv_ball.velocity_z > 0 && bv_touches == 2);
};

void(entity player, float sign) BV_CheckOutsideRoute =
{
    local entity hitter;
    local vector wide;
    BV_MatchServe();
    hitter = bv_opponent1;
    BV_ResetActor(hitter, '164 0 24' + '0 48 0' * sign);
    bv_match_phase = BV_MATCH_RALLY;
    bv_ball_state = BV_LIVE;
    bv_touch_team = 1;
    bv_touch_actor = hitter;
    bv_touches = 1;
    bv_intercept = '78 0 69';
    bv_intercept_time = 1;
    BV_PlanBot(hitter, 1, FALSE);
    BV_Assert("passer-opens-outside-setter", hitter.bv_goal_y * sign > 100 && hitter.bv_goal_x > 105);
    setorigin(hitter, hitter.bv_goal);
    bv_touches = 2;
    bv_touch_actor = bv_opponent2;
    bv_intercept = '65 0 98' + '0 78 0' * sign;
    bv_intercept_time = 1.6;
    BV_PlanBot(hitter, 1, FALSE);
    wide = hitter.bv_goal;
    bv_intercept_time = 0.54;
    BV_PlanBot(hitter, 1, FALSE);
    BV_Assert("outside-route-closes-for-plant", wide_y * sign > 95 &&
        hitter.bv_goal_y * sign < 86 && hitter.bv_goal_x < wide_x);
    BV_MatchServe();
    bv_touch_team = 1;
    bv_touch_actor = hitter;
    bv_touches = 1;
    bv_intercept = '38 0 69';
    bv_intercept_time = 0.16;
    BV_PlanBot(hitter, 1, FALSE);
    BV_Assert("short-pass-skips-outside-route", !hitter.bv_open_side && fabs(hitter.bv_goal_y) < 60);
};

void(entity player, float step, float sign) BV_CheckLanding =
{
    local vector plant, drift;
    local float i, stable;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-96 0 44');
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    bv_touch_team = -1;
    bv_touch_actor = bv_partner;
    bv_touches = 2;
    BV_BeginPreparation(player, 1);
    player.bv_prepare_started = time - 0.45;
    player.velocity = '28 0 0' + '0 70 0' * sign;
    BV_Animate(player);
    BV_Contact(player, BV_StrikePalm(player));
    drift = player.bv_strike_drift;
    BV_Assert("spike-carries-approach-speed", drift_x > 20 && vlen(drift) <= 82.1 &&
        player.bv_brace_side == sign);
    // Exercise bot movement with the same post-contact state.
    player.bv_isbot = TRUE;
    player.bv_goal = player.origin;
    frametime = step;
    BV_MoveBot(player);
    BV_Assert("post-hit-air-drift", player.velocity_x == drift_x && player.velocity_y == drift_y);
    time = time + 0.23;
    player.velocity_z = -68;
    BV_Animate(player);
    BV_Assert("kick-starts-above-sand", (sign && player.frame == BV_ANIM_AIR_BALANCE + (sign < 0)) ||
        (!sign && player.bv_anim_clip != BV_ANIM_AIR_BALANCE));
    time = time + 0.15;
    player.flags = player.flags | FL_ONGROUND;
    setorigin(player, '-85 0 24');
    plant = player.origin;
    player.bv_goal = '-185 0 24';
    stable = TRUE;
    i = 0;
    while (i < 0.195)
    {
        BV_MoveBot(player);
        if (vlen(player.origin - plant) > 0.1) stable = FALSE;
        if (!sign)
        {
            dprint("BEACH PLANT ", ftos(step), " ", ftos(player.frame), " ");
            dprint(ftos(player.origin_x), " ", ftos(player.origin_y), " ", ftos(player.origin_z), " ", ftos(player.angles_y), "\n");
        }
        if (i == 0 && sign) BV_Assert("free-leg-before-brace", player.bv_anim_clip == BV_ANIM_BALANCE);
        i = i + step;
        time = time + step;
    }
    BV_Assert("hold-plant-through-weight-transfer", stable && (sign || player.bv_anim_clip == BV_ANIM_ATTACK_LAND));
    if (sign)
    {
        BV_Assert("brace-on-leading-hand", (sign > 0 && player.bv_anim_clip == BV_ANIM_RISE_L) ||
            (sign < 0 && player.bv_anim_clip == BV_ANIM_RISE_R));
        time = time + 0.5;
    }
    time = time + 0.02;
    BV_MoveBot(player);
    time = time + step;
    BV_MoveBot(player);
    BV_Assert("first-step-releases-plant", player.velocity_x < 0 && player.bv_anim_clip == BV_ANIM_BACKPEDAL);
    player.bv_isbot = FALSE;
};

void(entity player, float step, float sign) BV_CheckBrake =
{
    local entity cover;
    local vector before;
    BV_MatchServe();
    cover = bv_partner;
    BV_ResetActor(cover, '-145 0 24');
    cover.bv_defense_role = 2;
    cover.velocity = '0 150 0' * sign;
    cover.bv_goal = cover.origin - cover.velocity;
    bv_match_phase = BV_MATCH_RALLY;
    bv_touch_team = 1;
    bv_touches = 2;
    bv_ball_state = BV_LIVE;
    setorigin(bv_ball, '62 0 107');
    frametime = step;
    before = cover.origin;
    BV_MoveBot(cover);
    BV_Assert("cover-brakes-on-outside-hip", cover.bv_brake_side == sign &&
        cover.velocity_y * sign > 0 && cover.velocity_y * sign < 150 && cover.bv_brake_at == time);
    time = time + 0.24;
    BV_MoveBot(cover);
    BV_Assert("brake-never-arms-dive", vlen(cover.origin - before) > 0 && !cover.bv_preparing &&
        !cover.bv_dive_until && !cover.bv_dive_ready && !cover.bv_contact_latched &&
        bv_touches == 2 && (cover.bv_anim_clip == BV_ANIM_RISE_L || cover.bv_anim_clip == BV_ANIM_RISE_R));
    BV_BeginPreparation(cover, 1);
    BV_MoveBot(cover);
    BV_Assert("brake-yields-to-next-read", !cover.bv_brake_at && cover.bv_preparing && !cover.bv_recover_until);
};

// Follow a fixed third-ball forecast at game cadence, including the normal
// 80 ms steering updates. Measure the body against the set, not just its goal.
void(float side, float left, float step) BV_CheckCloseSteps =
{
    local entity hitter;
    local vector delta, wrong, palm;
    local float jump_at, plan_at, first, brake, close, previous, phase, forward;
    BV_MatchServe();
    hitter = bv_opponent1;
    bv_touch_actor = bv_opponent2;
    if (side < 0)
    {
        hitter = bv_partner;
        bv_touch_actor = bv_match_owner;
    }
    BV_ResetActor(hitter, '124 0 0' * side + '0 0 24');
    hitter.bv_left_handed = left;
    bv_match_phase = BV_MATCH_RALLY;
    bv_ball_state = BV_LIVE;
    bv_holder = world;
    bv_touch_team = side;
    bv_touches = 2;
    bv_intercept = '65 0 0' * side + '0 0 98';
    frametime = step;
    jump_at = time + BV_ATTACK_APPROACH;
    first = brake = close = plan_at = previous = 0;
    forward = TRUE;
    while (time < jump_at + 0.12 && (hitter.flags & FL_ONGROUND))
    {
        if (time + 0.0001 >= plan_at)
        {
            bv_intercept_time = jump_at - time - BV_ApproachWait(0);
            BV_PlanBot(hitter, side, FALSE);
            plan_at = time + 0.08;
        }
        if (!(hitter.flags & FL_ONGROUND)) break;
        BV_MoveBot(hitter);
        BV_Animate(hitter);
        if (hitter.bv_anim_clip == BV_ANIM_APPROACH)
        {
            phase = (hitter.frame - BV_ANIM_APPROACH) / (BV_ANIM_APPROACH_COUNT - 1);
            if (phase < previous) forward = FALSE;
            previous = phase;
            if (fabs(phase - BV_APPROACH_FIRST) < 0.03) first = TRUE;
            if (fabs(phase - BV_APPROACH_LONG) < 0.03) brake = hitter.origin_x * side;
            if (fabs(phase - BV_APPROACH_CLOSE) < 0.03) close = hitter.origin_x * side;
        }
        time = time + step;
    }
    // The planted heel moves back 10.5 units relative to the body.
    // Allow for one sampled pose either side of the two contacts.
    BV_Assert("setup-long-quick-close", first && forward && fabs(brake - close - 10.5) < 3.5 &&
        close > 76 && fabs(close - hitter.origin_x * side) < 3.5);
    delta = hitter.origin - bv_intercept;
    BV_Assert("plants-behind-hitting-shoulder", !(hitter.flags & FL_ONGROUND) &&
        delta_x * side > 12 && delta_x * side < 18 &&
        fabs(delta_y + side * BV_HandSign(hitter) * BV_PALM_RIGHT) < 2);
    palm = BV_StrikePalm(hitter);
    wrong = palm;
    wrong_y = 2 * hitter.origin_y - palm_y;
    BV_Assert("close-lines-up-striking-palm", fabs(palm_y - bv_intercept_y) < 2 &&
        BV_PalmSweep(hitter, palm, palm) == 0 && BV_PalmSweep(hitter, wrong, wrong) < 0);
    BV_MatchServe();
};

void(entity player, float step) BV_CheckBlockRise =
{
    local float i, found, previous;
    BV_BlockTestRally(player);
    player.bv_takeoff_at = player.bv_block_started = time;
    frametime = step;
    previous = -30;
    i = 0;
    while (i <= 0.3001)
    {
        BV_Animate(player);
        if (fabs(i - 0.10) < 0.001)
            BV_Assert("hands-rise-before-press", player.frame == BV_ANIM_BLOCK_PIKE + 4);
        if (i >= 0.1999)
        {
            if (fabs(i - 0.20) < 0.001)
                BV_Assert("rising-block-behind-tape", player.frame == BV_ANIM_BLOCK_PIKE + 7 &&
                    !BV_FindBlock('30 5 94', '-2 5 94'));
            found = BV_FindBlock('30 5 94', '-30 5 94');
            if (!found || bv_block_point_x < previous - 0.01) previous = 100;
            else previous = bv_block_point_x;
            dprint("BEACH PRESS ", ftos(i), " ", ftos(bv_block_point_x + 22), "\n");
        }
        time = time + step;
        i = i + step;
    }
    BV_Assert("press-reaches-tape-progressively", fabs(previous) < 0.01);
};

void(entity player, float step) BV_CheckDefenseRead =
{
    local entity front;
    BV_BlockTestRally(player);
    front = bv_partner;
    BV_ResetActor(player, '-180 -45 24');
    BV_ResetActor(front, '-22 0 24');
    frametime = step;
    bv_touches = 2;
    setorigin(bv_ball, '140 0 120');
    bv_ball.velocity = '0 0 -50';
    BV_PlanDefense(-1);
    BV_Animate(front);
    BV_Assert("deep-set-pulls-blocker", front.bv_defense_role == 1 && !front.bv_blocking &&
        front.bv_goal_x < -65 && front.bv_anim_clip == BV_ANIM_PEEL);
    time = time + 0.29;
    BV_PlanDefense(-1);
    BV_Animate(front);
    BV_Assert("pull-does-not-restart", front.bv_anim_clip == BV_ANIM_PEEL &&
        front.frame >= BV_ANIM_PEEL + (BV_ANIM_PEEL_COUNT - 1) * 0.5 &&
        !BV_FindBlock('30 0 94', '-30 0 94'));
    setorigin(bv_ball, '65 0 140');
    BV_PlanDefense(-1);
    BV_Assert("tight-set-restores-block", !front.bv_peel_until && front.bv_blocking);
    BV_ResetActor(front, '-22 0 24');
    bv_touches = 1;
    player.bv_defense_role = 0;
    bv_touch_was_block = FALSE;
    setorigin(bv_ball, '50 74 106');
    setorigin(bv_opponent2, '55 74 40');
    bv_opponent2.flags = bv_opponent2.flags - (bv_opponent2.flags & FL_ONGROUND);
    BV_PlanDefense(-1);
    BV_Assert("late-jump-outside-lane-pulls-blocker", front.bv_peel_until > time &&
        !front.bv_blocking && front.bv_goal_y > 42);

    player.v_angle_y = 0;
    player.velocity = '0 135 0';
    BV_Animate(player);
    BV_Assert("cross-left-on-pursuit", player.bv_anim_clip == BV_ANIM_CROSS_L);
    time = time + 0.11;
    player.velocity_y = 102;
    BV_Animate(player);
    BV_Assert("keep-cross-through-small-slowdown", player.bv_anim_clip == BV_ANIM_CROSS_L);
    time = time + 0.06;
    player.velocity_y = 68;
    BV_Animate(player);
    BV_Assert("shuffle-out-of-cross", player.bv_anim_clip == BV_ANIM_SHUFFLE_L);
    time = time + 0.11;
    player.velocity_y = 0;
    BV_Animate(player);
    BV_Assert("cross-brakes-into-read", player.bv_anim_clip == BV_ANIM_RECEIVE_READ);
    time = time + 0.12;
    player.velocity_y = -136;
    BV_Animate(player);
    BV_Assert("cross-right-on-pursuit", player.bv_anim_clip == BV_ANIM_CROSS_R);
};

void(entity player, float step) BV_CheckKneeSave =
{
    local entity runner;
    local float i, plan, gather, brace, shift;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-150 42 24');
    bv_touches = 1;
    bv_touch_team = -1;
    bv_touch_actor = bv_last_player = player;
    runner = bv_partner;
    BV_ResetActor(runner, '-108 0 24');
    runner.angles_y = runner.v_angle_y = runner.bv_body_yaw = 0;
    shift = 9;
    if (step < 0.015) shift = -9;
    setorigin(bv_ball, '-72 0 52' + '0 1 0' * shift);
    bv_ball.velocity = '0 0 -48';
    bv_ball_spin = '0 0 0';
    bv_ball_float = 0;
    bv_accumulator = 0;
    frametime = step;
    i = plan = gather = brace = 0;
    while (i < 0.6 && bv_touches == 1 && bv_ball_state == BV_LIVE)
    {
        if (i + 0.0001 >= plan)
        {
            BV_PlanBot(runner, -1, TRUE);
            plan = plan + 0.08;
        }
        BV_MoveBot(runner);
        if (runner.frame == BV_ANIM_SCOOT_L && shift > 0) brace = TRUE;
        if (runner.frame == BV_ANIM_SCOOT_R && shift < 0) brace = TRUE;
        if (brace && runner.frame == runner.bv_scoot + 1 && runner.origin_x > -106) gather = TRUE;
        BV_UpdateBall();
        time = time + step;
        i = i + step;
    }
    BV_Animate(runner);
    BV_Assert("knee-shuffle-into-gather", brace && gather);
    BV_Assert("low-second-ball-reaches-platform", gather && bv_touch_actor == runner &&
        bv_touches == 2 && runner.bv_kind == BV_PASS && bv_ball.velocity_z > 120 &&
        runner.frame == BV_ANIM_KNEE_SAVE && bv_display_frame == runner.frame);
    time = time + 0.30;
    BV_PlanBot(runner, -1, TRUE);
    BV_MoveBot(runner);
    BV_Assert("save-braces-before-pursuit", runner.frame == BV_ANIM_KNEE_SAVE + 3);
    time = time + 0.28;
    BV_MoveBot(runner);
    BV_Assert("save-returns-to-play", runner.bv_anim_clip != BV_ANIM_KNEE_SAVE && vlen(runner.velocity) > 0);
};

void(entity player, float step) BV_CheckRecovery =
{
    local float motion, i;
    local vector aim, start;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-110 0 24');
    frametime = step;
    player.bv_kind = BV_PASS;
    player.bv_pass_lane = BV_LANE_LOW;
    player.bv_finish_started = player.bv_last_contact = time - 0.41;
    player.velocity = '86 0 0';
    BV_Animate(player);
    BV_Assert("low-pass-holds-brace", player.frame == BV_ANIM_KNEE_DRIVE + 2 &&
        player.weaponframe == player.frame);
    time = time + 0.21;
    BV_Animate(player);
    BV_Assert("leg-drives-before-stride", player.frame == BV_ANIM_KNEE_DRIVE + 4);
    time = time + 0.12;
    BV_Animate(player);
    BV_Assert("low-pass-resumes-stride", player.bv_anim_clip == BV_ANIM_JOG);
    player.bv_kind = BV_SET;
    player.bv_pass_lane = 0;
    player.bv_covering = TRUE;
    player.bv_finish_started = player.bv_last_contact = time - 0.24;
    BV_Animate(player);
    BV_Assert("setter-holds-into-cover", player.frame == BV_ANIM_SET + 9);
    time = time + 0.18;
    BV_Animate(player);
    BV_Assert("setter-folds-into-cover", player.frame == BV_ANIM_SET + 14);
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("setter-leaves-release", !player.bv_finish_started && player.bv_anim_clip == BV_ANIM_JOG);

    motion = autocvar_bv_body_motion;
    autocvar_bv_body_motion = 1;
    player.view_ofs = '0 0 27';
    start = player.origin;
    aim = player.v_angle;
    player.bv_anim_clip = BV_ANIM_APPROACH;
    player.frame = BV_ANIM_APPROACH + 20;
    BV_UpdateEyes(player);
    BV_Assert("approach-eye-rate-limited", fabs(27 - player.view_ofs_z - 32 * step) < 0.01);
    i = 0;
    while (i < 0.12) { BV_UpdateEyes(player); i = i + step; }
    BV_Assert("eyes-lower-with-close", fabs(player.view_ofs_z - 23.8) < 0.1);
    player.bv_anim_clip = BV_ANIM_BLOCK_LOAD;
    player.frame = BV_ANIM_BLOCK_LOAD + 3;
    BV_UpdateEyes(player);
    BV_Assert("eyes-follow-block-load", player.view_ofs_z < 23.6);
    player.bv_anim_clip = BV_ANIM_PASS_LOW;
    BV_UpdateEyes(player);
    BV_Assert("eyes-follow-pass", fabs(player.view_ofs_z - 23.4) < 0.1);
    player.bv_anim_clip = BV_ANIM_LAND;
    player.bv_anim_started = time - 0.12;
    BV_UpdateEyes(player);
    BV_Assert("eyes-absorb-landing", player.view_ofs_z > 23.6 && player.view_ofs_z < 24.3);
    autocvar_bv_body_motion = 0;
    i = 0;
    while (i < 0.16) { BV_UpdateEyes(player); i = i + step; }
    BV_Assert("steady-camera-preserves-aim", player.view_ofs == '0 0 27' &&
        player.origin == start && player.v_angle == aim);
    autocvar_bv_body_motion = motion;
};

void(entity player) BV_RunMovementTests =
{
    local float saved, step, accumulator, gravity;
    saved = time;
    step = frametime;
    accumulator = bv_accumulator;
    BV_ReportReach(BV_ANIM_CHASE_BUMP);
    BV_CheckFloatPath(player, 0.02);
    BV_CheckFloatPath(player, 0.01);
    autocvar_bv_left_handed = 1;
    BV_CheckFloatPath(player, 0.02);
    BV_Assert("left-kit-matches-view", player.model == "progs/bv_athlete_left.iqm" &&
        player.weaponmodel == "progs/bv_hands_left.iqm");
    autocvar_bv_left_handed = 0;
    gravity = autocvar_bv_gravity;
    BV_CheckFloatApex(player, 100);
    BV_CheckFloatApex(player, 800);
    BV_CheckHighToss(player, 100);
    autocvar_bv_left_handed = 1;
    BV_CheckHighToss(player, 800);
    autocvar_bv_left_handed = 0;
    autocvar_bv_gravity = gravity;
    BV_StartMatch(player);
    BV_ReportReach(BV_ANIM_KNEE_SAVE);
    BV_ReportReach(BV_ANIM_SEAM_L);
    BV_ReportReach(BV_ANIM_SEAM_R);
    BV_ReportReach(BV_ANIM_HIGH_SAVE_L);
    BV_ReportReach(BV_ANIM_HIGH_SAVE_R);
    BV_CheckTransitions(player, 0.02, 1);
    BV_CheckTransitions(player, 0.01, -1);
    BV_CheckBlockRise(player, 0.02);
    BV_CheckBlockRise(player, 0.01);
    BV_CheckDefenseRead(player, 0.02);
    BV_CheckDefenseRead(player, 0.01);
    BV_CheckKneeSave(player, 0.02);
    BV_CheckKneeSave(player, 0.01);
    BV_CheckRecovery(player, 0.02);
    BV_CheckRecovery(player, 0.01);
    BV_BlockTestRally(player);
    BV_Assert("both-palms-cover-center", BV_FindBlock('30 0 94', '-30 0 94') && !bv_block_hand);
    BV_BlockContact('-500 0 0');
    BV_Animate(player);
    BV_Assert("roof-presses-down-once", bv_ball.velocity_z < -75 && bv_ball.velocity_x > 0 &&
        vlen(bv_ball.velocity) < 500 && bv_touches == 1 && player.frame == BV_ANIM_ROOF_C + 1 &&
        player.weaponframe == player.frame && !BV_FindBlock('30 0 94', '-30 0 94'));
    time = time + 0.22;
    BV_Animate(player);
    BV_Assert("roof-retracts-before-landing", player.frame == BV_ANIM_ROOF_C + 2);
    BV_BlockTestRally(player);
    player.bv_anim_clip = BV_ANIM_BLOCK_R;
    BV_Assert("roof-shifts-with-press", BV_FindBlock('30 -5.5 94', '-30 -5.5 94') && !bv_block_hand);
    BV_BlockContact('-500 0 0');
    BV_Assert("both-wrists-follow-lane", player.bv_fold_clip == BV_ANIM_ROOF_R && bv_ball.velocity_z < 0);
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-165 0 24');
    bv_touch_team = -1;
    bv_touch_actor = bv_partner;
    bv_touches = 1;
    BV_BeginPreparation(player, 1);
    player.bv_prepare_started = time - 0.42;
    player.bv_charge = 0.5;
    player.v_angle_y = player.angles_y = 180;
    player.velocity = '-90 0 0';
    BV_Contact(player, player.origin - '23.75 0 -14.42');
    BV_Animate(player);
    BV_Assert("manual-reverse-bump-keeps-aim", player.frame == BV_ANIM_CHASE_BUMP &&
        player.weaponframe == player.frame && bv_ball.velocity_x > 0 && bv_ball.velocity_z > 0);
    BV_CheckCloseSteps(1, FALSE, 0.02);
    BV_CheckCloseSteps(1, TRUE, 0.01);
    BV_CheckCloseSteps(-1, FALSE, 0.01);
    BV_CheckCloseSteps(-1, TRUE, 0.02);
    BV_CheckOutsideRoute(player, 1);
    BV_CheckOutsideRoute(player, -1);
    BV_CheckMovingSet(player, 0.02, FALSE);
    BV_CheckMovingSet(player, 0.01, FALSE);
    BV_CheckMovingSet(player, 0.02, TRUE);
    BV_CheckMovingSet(player, 0.01, TRUE);
    BV_CheckLanding(player, 0.02, 0);
    BV_CheckLanding(player, 0.01, 0);
    BV_CheckLanding(player, 0.02, 1);
    BV_CheckLanding(player, 0.01, -1);
    BV_CheckBrake(player, 0.02, 1);
    BV_CheckBrake(player, 0.01, -1);
    BV_StopMatch();
    time = saved;
    frametime = step;
    bv_accumulator = accumulator;
    BV_TestReset(player);
};
