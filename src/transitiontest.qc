// SPDX-License-Identifier: GPL-2.0-or-later
// Exercise the reads and the moving contacts on both server clocks.
void(entity player, float step, float sign) BV_CheckOverheadSave =
{
    local entity runner;
    local vector across, before;
    local float t, plan, expected, raised;
    frametime = step;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-150 0 24');
    bv_touch_team = -1;
    bv_touches = 1;
    bv_touch_actor = bv_last_player = player;
    runner = bv_partner;
    across = '0 1 0' * sign;
    BV_ResetActor(runner, '-104 0 24' + across * 91);
    setorigin(bv_ball, '-104 0 148' + across * 173);
    bv_ball.velocity = '0 0 -30';
    bv_ball_spin = '0 0 0';
    bv_ball_float = bv_accumulator = 0;
    expected = BV_ANIM_HIGH_SAVE_R;
    if (sign < 0) expected = BV_ANIM_HIGH_SAVE_L;
    plan = t = raised = 0;
    while (t < 1 && bv_last_player == player && bv_ball_state == BV_LIVE)
    {
        if (t + 0.0001 >= plan)
        {
            BV_PlanBot(runner, -1, TRUE);
            plan = plan + 0.08;
        }
        BV_MoveBot(runner);
        if (runner.frame == expected && bv_ball.origin_z > 72) raised = TRUE;
        BV_UpdateBall();
        time = time + step;
        t = t + step;
    }
    BV_Assert("overhead-save-meets-high-shank", raised && bv_touch_actor == runner &&
        bv_touches == 2 && bv_display_frame == expected && runner.bv_kind == BV_PASS &&
        bv_ball.origin_z > 64 && bv_ball.velocity_z > 0 && bv_ball.velocity * across < 0);
    before = runner.origin;
    t = 0;
    while (t < 0.26)
    {
        BV_MoveBot(runner);
        time = time + step;
        t = t + step;
    }
    BV_Assert("overhead-save-runs-through-touch", runner.velocity * across > 20 &&
        (runner.origin - before) * across > 14 && runner.frame == expected + 2);
    runner.bv_goal = before - across * 60;
    while (t < 0.55)
    {
        BV_MoveBot(runner);
        time = time + step;
        t = t + step;
    }
    BV_Assert("overhead-save-brakes-and-turns", runner.velocity * across < 0 &&
        runner.bv_anim_clip != expected && runner.origin * across < 208);
};

void(entity player, float step) BV_CheckAttackRead =
{
    local entity front;
    local float i;
    BV_BlockTestRally(player);
    frametime = step;
    BV_ResetActor(player, '-150 -40 24');
    front = bv_partner;
    BV_ResetActor(front, '-22 0 24');
    bv_touches = 2;
    setorigin(bv_ball, '62 0 120');
    bv_ball.velocity = '0 0 -70';
    BV_PlanDefense(-1);
    BV_Assert("cover-reads-hitter", player.bv_read_at > time && !front.bv_read_at);
    time = player.bv_read_at - 0.09;
    BV_Animate(player);
    BV_Assert("split-on-attack", player.bv_anim_clip == BV_ANIM_SPLIT_STEP &&
        player.frame == player.weaponframe && (player.flags & FL_ONGROUND));
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("split-plants-at-strike", player.frame >= BV_ANIM_SPLIT_STEP + 6);
    BV_BeginPreparation(player, 1);
    BV_Animate(player);
    BV_Assert("split-yields-to-pass", player.bv_anim_clip != BV_ANIM_SPLIT_STEP);

    // A dig goes wide as the front player descends. Leave the committed
    // block lane alone, then carry the turn across the landing.
    front.flags = front.flags - (front.flags & FL_ONGROUND);
    front.bv_block_started = time - 0.53;
    front.bv_anim_air = TRUE;
    front.bv_anim_air_started = front.bv_block_started;
    front.bv_anim_clip = BV_ANIM_BLOCK_PIKE;
    front.velocity = '0 0 -75';
    front.bv_goal = '-40 135 24';
    front.bv_blocking = FALSE;
    bv_touch_team = -1;
    bv_touches = 1;
    setorigin(bv_ball, '-64 120 92');
    BV_MoveBot(front);
    BV_Assert("block-opens-before-landing", front.bv_pursuit_until > time &&
        front.angles_y > 0 && front.angles_y <= 480 * step + 0.01 && front.velocity_y > 20 &&
        front.bv_anim_clip != BV_ANIM_TAKEOFF);
    front.flags = front.flags | FL_ONGROUND;
    front.velocity_z = 0;
    front.v_angle_y = 95;
    i = 0;
    while (i < 0.08)
    {
        time = time + step;
        BV_MoveBot(front);
        i = i + step;
    }
    BV_Assert("block-lands-into-chase", front.origin_y > 4 && front.velocity_y > 60 &&
        front.bv_anim_clip != BV_ANIM_LAND && front.bv_anim_clip != BV_ANIM_READY);
};

void(entity player, float step) BV_CheckHeavyDig =
{
    local vector entry;
    BV_BlockTestRally(player);
    frametime = step;
    BV_ResetActor(player, '-125 0 24');
    BV_BeginPreparation(player, 1);
    entry = player.origin + '22 0 12';
    setorigin(bv_ball, entry);
    bv_ball.velocity = '-610 0 -60';
    BV_Contact(player, entry);
    BV_Animate(player);
    BV_Assert("heavy-dig-carries-back", player.frame == BV_ANIM_DIG &&
        player.bv_recoil > 0.9 && player.velocity_x < -40 && bv_display_frame == player.frame);
    time = time + 0.24;
    BV_Animate(player);
    BV_Assert("heavy-dig-sits", player.frame == BV_ANIM_DIG + 2 && player.weaponframe == player.frame);
    time = time + 0.19;
    BV_Animate(player);
    BV_Assert("heavy-dig-braces", player.frame == BV_ANIM_DIG + 3);
    time = time + 0.26;
    BV_Animate(player);
    BV_Assert("heavy-dig-releases", player.bv_anim_clip != BV_ANIM_DIG);
};

void(entity player, float step, float won) BV_CheckPairWalk =
{
    local float t, moving, tap, shoulder, exit;
    local entity a, b;
    local vector start;
    BV_MatchServe();
    a = bv_opponent1;
    b = bv_opponent2;
    BV_ResetActor(a, '100 -30 24');
    BV_ResetActor(b, '100 30 24');
    frametime = step;
    start = player.origin;
    BV_MatchPoint(won, "BALL DOWN");
    t = moving = tap = shoulder = exit = 0;
    while (t < 1.85)
    {
        time = time + step;
        BV_UpdateBots();
        if (a.bv_anim_clip == BV_ANIM_SLAP_UP && b.bv_anim_clip == BV_ANIM_SLAP_DOWN)
        {
            if (vlen(a.velocity) > 10) moving = TRUE;
            if (a.frame == BV_ANIM_SLAP_UP + 3 && b.frame == BV_ANIM_SLAP_DOWN + 3 &&
                fabs(vlen(a.origin - b.origin) - 39) < 0.5) tap = TRUE;
        }
        if (a.frame == BV_ANIM_SHOULDER_TAP + 1 && b.frame == BV_ANIM_SHOULDER_TAP + 1 &&
            fabs(vlen(a.origin - b.origin) - 38) < 0.5) shoulder = TRUE;
        if (tap && vlen(a.origin - b.origin) > 51) exit = TRUE;
        t = t + step;
    }
    BV_Assert("partners-walk-through-tap", moving && tap && exit && player.origin == start);
    if (won > 0) BV_Assert("winners-touch-shoulders", shoulder);
    else BV_Assert("consolation-without-celebration", !shoulder && tap);
};

void(entity player, float step) BV_CheckServeRhythm =
{
    local float t, heel, close, lift;
    local vector first;
    frametime = step;
    bv_serving_team = -1;
    BV_MatchServe();
    time = time + 0.34;
    BV_Animate(player);
    BV_UpdateBall();
    first = bv_ball.angles;
    time = time + 0.42;
    BV_Animate(player);
    BV_UpdateBall();
    BV_Assert("server-rolls-to-other-palm", player.frame == BV_ANIM_CARRY + 2 &&
        vlen(first - bv_ball.angles) > 40 && bv_ball.origin == BV_CarryPoint(player) &&
        bv_ball_spin == '0 0 0');
    player.bv_serve_style = BV_TOPSPIN_SERVE;
    BV_BeginPreparation(player, 1);
    heel = close = lift = t = 0;
    while (t < 0.95)
    {
        if (t >= 0.78 && (player.flags & FL_ONGROUND))
        {
            player.flags = player.flags - FL_ONGROUND;
            player.velocity_z = BV_JumpSpeed();
        }
        BV_Animate(player);
        if (player.frame >= BV_ANIM_JUMP_SERVE + 11 && player.frame <= BV_ANIM_JUMP_SERVE + 13) heel = TRUE;
        if (heel && player.frame == BV_ANIM_JUMP_SERVE + 15 && (player.flags & FL_ONGROUND)) close = TRUE;
        if (close && player.frame >= BV_ANIM_JUMP_SERVE + 18 && player.frame <= BV_ANIM_JUMP_SERVE + 22 &&
            player.weaponframe == player.frame) lift = TRUE;
        time = time + step;
        t = t + step;
    }
    BV_Assert("toss-brake-close-and-drive", heel && close && lift);
};

void(entity player, float step, float sign) BV_CheckEarlyBreak =
{
    local entity hitter, cover;
    local vector before;
    BV_BlockTestRally(player);
    frametime = step;
    BV_ResetActor(player, '-22 0 24');
    cover = bv_partner;
    BV_ResetActor(cover, '-145 0 24');
    hitter = bv_opponent1;
    BV_ResetActor(hitter, '78 0 42');
    bv_touch_actor = bv_last_player = bv_opponent2;
    bv_touch_team = 1;
    bv_touches = 2;
    setorigin(bv_ball, '62 0 120');
    bv_ball.velocity = '0 0 -70';
    hitter.velocity_y = sign * 105;
    BV_PlanDefense(-1);
    BV_Assert("no-early-break-on-ground", cover.bv_goal_x == -145);
    hitter.flags = hitter.flags - (hitter.flags & FL_ONGROUND);
    BV_PlanDefense(-1);
    before = cover.origin;
    BV_MoveBot(cover);
    BV_Assert("read-approach-before-swing", cover.bv_goal_y * sign > 60 &&
        (cover.origin_y - before_y) * sign > 0 && !cover.bv_preparing &&
        bv_touches == 2 && !cover.bv_contact_latched);

    // The other setter has released into cover, then reacts to a block.
    BV_ResetActor(cover, '-98 30 24');
    cover.bv_covering = TRUE;
    cover.bv_cover_at = time + 0.36;
    BV_Animate(cover);
    BV_Assert("cover-starts-open", cover.frame == BV_ANIM_COVER);
    time = time + 0.2;
    BV_Animate(cover);
    BV_Assert("cover-loads-beside-hitter", cover.frame == BV_ANIM_COVER + 2);
    time = time + 0.14;
    BV_Animate(cover);
    BV_Assert("cover-sinks-at-strike", cover.frame == BV_ANIM_COVER + 3 && cover.frame == cover.weaponframe);
    BV_BeginPreparation(cover, 1);
    BV_Animate(cover);
    BV_Assert("cover-interruptible-on-rebound", cover.bv_anim_clip != BV_ANIM_COVER && cover.bv_preparing);
};

// Follow the server from the deep formation into the first block. Keep the
// old front-player assignment on a float and never move the human for them.
void(entity player, float step) BV_CheckServeDefense =
{
    local entity runner, back;
    local float home, away;
    local vector start;
    home = bv_home_score; away = bv_away_score;
    frametime = step;
    bv_home_score = 1; bv_away_score = 0;
    bv_serving_team = 1;
    BV_MatchServe();
    runner = bv_server; back = bv_opponent1;
    start = player.origin;
    BV_Animate(player);
    BV_Animate(bv_partner);
    BV_Assert("distinct-receiver-stances", player.frame == BV_ANIM_RECEIVE_READ &&
        bv_partner.frame == BV_ANIM_RECEIVE_READ + BV_ANIM_RECEIVE_READ_COUNT - 1);
    BV_Assert("jump-server-partner-stays-deep", runner == bv_serve_blocker && back.origin_x > 155);
    BV_MatchContact(runner);
    bv_holder = world;
    bv_ball_state = BV_LIVE;
    bv_serve_pending = FALSE;
    setorigin(bv_ball, '-145 0 94');
    bv_ball.velocity = '0 0 -65';
    bv_ball_spin = '0 0 0';
    BV_PlanBot(runner, 1, TRUE);
    BV_PlanBot(back, 1, TRUE);
    BV_Assert("server-runs-through-middle", runner.bv_goal_x <= 35 && back.bv_goal_x > 145 &&
        player.origin == start && !runner.bv_blocking);
    BV_ResetActor(runner, '248 0 24');
    runner.bv_kind = BV_SERVE;
    runner.bv_anim_air = TRUE;
    runner.bv_anim_air_started = time - 0.7;
    runner.bv_last_contact = time - 0.34;
    runner.bv_goal = '32 0 24';
    runner.velocity = '-92 0 0';
    BV_Animate(runner);
    BV_Assert("serve-lands-on-guide-foot", runner.frame == BV_ANIM_SERVE_LAND &&
        runner.frame == runner.weaponframe);
    time = time + 0.18;
    BV_MoveBot(runner);
    BV_Assert("serve-keeps-inward-momentum", runner.origin_x < 248 && runner.velocity_x < -70 &&
        runner.frame == BV_ANIM_SERVE_LAND + 2);
    time = time + 0.20;
    BV_MoveBot(runner);
    BV_Assert("serve-landing-releases-stride", runner.bv_anim_clip != BV_ANIM_SERVE_LAND &&
        runner.bv_anim_clip != BV_ANIM_ATTACK_LAND && runner.velocity_x < -70);
    BV_MatchContact(player);
    BV_MatchContact(bv_partner);
    setorigin(bv_ball, '-55 0 160');
    BV_PlanDefense(1);
    BV_Assert("server-keeps-first-block", runner.bv_defense_role == 1 && back.bv_defense_role == 2);
    BV_MatchContact(runner);
    BV_Assert("return-clears-serve-role", bv_serve_blocker == world);
    bv_home_score = 0;
    BV_MatchServe();
    BV_Assert("float-keeps-front-partner", bv_serve_blocker == world && back.origin_x == 78);
    bv_home_score = home; bv_away_score = away;
};

void(entity player, float step, float sign) BV_CheckRallyFinishes =
{
    local entity setter, hitter;
    local float expected, apex, depth, speed, left_bot;
    local vector entry;
    frametime = step;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-145 0 24');
    bv_opponent1.bv_kind = BV_SERVE;
    bv_touches = 0;
    BV_BeginPreparation(player, 1);
    BV_ContactZone(player, player.origin + '0 0 20');
    entry = bv_hand_position - '0 0 11';
    setorigin(bv_ball, entry);
    bv_ball.velocity = '-280 0 -100';
    BV_Contact(player, entry);
    BV_Animate(player);
    BV_Assert("balanced-low-contact", player.frame == BV_ANIM_PASS_LOW &&
        player.bv_knee_pop && bv_display_frame == player.frame && bv_touches == 1);
    time = time + 0.32;
    BV_Animate(player);
    BV_Assert("controlled-pass-skips-brace", player.frame == BV_ANIM_KNEE_POP + 1 &&
        player.frame == player.weaponframe);
    time = time + 0.19;
    player.velocity = '130 0 0';
    BV_Animate(player);
    BV_Assert("knee-pop-into-approach", player.bv_anim_clip == BV_ANIM_RUN);

    BV_BlockTestRally(player);
    setter = bv_opponent1; hitter = bv_opponent2;
    BV_ResetActor(setter, '134 0 24');
    BV_ResetActor(hitter, '91 50 24');
    bv_touch_actor = bv_last_player = hitter;
    bv_touches = 1;
    setorigin(bv_ball, '120 0 93');
    bv_ball.velocity = '0 0 -130';
    bv_ball_spin = '0 0 0';
    BV_PlanBot(setter, 1, TRUE);
    depth = setter.bv_shot_target_x; apex = setter.bv_shot_apex;
    BV_BotBuildShot(setter, bv_ball.origin);
    speed = bv_shot_velocity_z;
    setorigin(hitter, '221 105 24');
    hitter.bv_recover_until = time + 0.9;
    BV_PlanBot(setter, 1, TRUE);
    BV_BotBuildShot(setter, bv_ball.origin);
    BV_Assert("late-hitter-gets-higher-deeper-set", setter.bv_plan_kind == BV_SET &&
        setter.bv_shot_apex > apex + 20 && setter.bv_shot_target_x > depth + 8 &&
        setter.bv_shot_target_y == 80 && bv_shot_velocity_z > speed);
    // A jump set inherits the running velocity through release. The selected
    // foot follows travel even when a left-handed setter turns to cover.
    left_bot = autocvar_bv_left_bot;
    if (sign < 0) autocvar_bv_left_bot = setter.skin;
    BV_ResetActor(setter, '62 0 46');
    autocvar_bv_left_bot = left_bot;
    setter.bv_plan_kind = setter.bv_on_two = BV_SET;
    setter.flags = setter.flags - (setter.flags & FL_ONGROUND);
    setter.velocity_y = -sign * 66;
    BV_BeginPreparation(setter, 1);
    setter.bv_action = 2;
    BV_ContactZone(setter, setter.origin);
    setorigin(bv_ball, bv_hand_position);
    BV_Contact(setter, bv_ball.origin);
    BV_Animate(setter);
    expected = BV_ANIM_DRIFT_L;
    if (sign < 0) expected = BV_ANIM_DRIFT_R;
    BV_Assert("running-set-starts-in-dish", setter.bv_kind == BV_SET && (sign > 0 || setter.bv_left_handed) &&
        setter.frame == expected && setter.weaponframe == expected);
    time = time + 0.21;
    setter.bv_goal = '82 0 24';
    BV_MoveBot(setter);
    BV_Assert("running-set-carries-through-release", setter.velocity_y * sign < -55 &&
        setter.frame == expected + 2 && bv_touches == 2);
    time = time + 0.18;
    setter.flags = setter.flags | FL_ONGROUND;
    setter.velocity = '0 0 0';
    BV_Animate(setter);
    BV_Assert("running-set-lands-staggered", setter.frame == expected + 4);

    BV_MatchServe();
    BV_ResetActor(setter, '24 0 24');
    BV_ResetActor(hitter, '85 0 24');
    bv_touch_team = 1; bv_touch_actor = setter; bv_touch_was_block = TRUE;
    BV_MatchPoint(1, "BALL DOWN");
    time = time + 0.60;
    BV_UpdateBots();
    BV_Assert("block-winner-clenches-before-tap", setter.frame == BV_ANIM_BLOCK_WIN + 1 &&
        hitter.bv_anim_clip != BV_ANIM_BLOCK_WIN && !bv_slap_at);
    time = time + 0.4;
    BV_UpdateBots();
    BV_Assert("block-win-releases-pair", setter.bv_anim_clip != BV_ANIM_BLOCK_WIN);
};

void(entity player, float step, float sign) BV_CheckTransitions =
{
    BV_CheckOverheadSave(player, step, sign);
    BV_CheckAttackRead(player, step);
    BV_CheckEarlyBreak(player, step, sign);
    BV_CheckHeavyDig(player, step);
    BV_CheckServeRhythm(player, step);
    BV_CheckPairWalk(player, step, sign);
    BV_CheckServeDefense(player, step);
    BV_CheckRallyFinishes(player, step, sign);
};
