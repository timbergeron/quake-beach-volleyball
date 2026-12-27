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

void(entity player, float step, float shank) BV_CheckMovingSet =
{
    local entity setter;
    local float i, plan, gather, window, knee, compressed;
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
    i = plan = gather = window = 0;
    while (i < 1.2 && bv_last_player == player && bv_ball_state == BV_LIVE)
    {
        if (i + 0.0001 >= plan)
        {
            BV_PlanBot(setter, -1, TRUE);
            plan = plan + 0.08;
        }
        BV_MoveBot(setter);
        if (setter.bv_anim_clip == BV_ANIM_SET_LOAD && vlen(setter.velocity) > 30) gather = 1;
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
        return;
    }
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
    time = time + 0.38;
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
    autocvar_bv_gravity = gravity;
    BV_StartMatch(player);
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
