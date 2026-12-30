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
    local float home, away, style;
    local vector start;
    home = bv_home_score; away = bv_away_score;
    frametime = step;
    style = player.bv_serve_style;
    bv_serving_team = -1;
    BV_MatchServe();
    player.bv_serve_style = BV_JUMP_FLOAT;
    BV_BeginPreparation(player, 1);
    player.bv_prepare_started = time - BV_ServeTime(player) + BV_HopFlight() - step;
    BV_UpdateBots();
    BV_Assert("jump-float-waits-for-human-input", bv_server == player && player.bv_serve_contact &&
        (player.flags & FL_ONGROUND) && player.velocity_z == 0);
    player.bv_serve_style = style;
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

// Ostrava 05:00–10:00. Run both directions and both simulation rates.
void(entity player, float step, float sign) BV_CheckNetChoices =
{
    local entity attacker;
    local vector across, hit;
    local float solo, landing, old_left;
    frametime = step;
    across = '0 1 0' * sign;
    solo = BV_ANIM_SOLO_L;
    landing = BV_ANIM_BLOCK_STEP_L;
    if (sign < 0) { solo = BV_ANIM_SOLO_R; landing = BV_ANIM_BLOCK_STEP_R; }
    BV_BlockTestRally(player);
    attacker = bv_opponent1;
    attacker.bv_kind = BV_ROLL;
    player.bv_block_started = 0;
    player.bv_takeoff_at = time - 0.30;
    player.velocity = across * 80;
    BV_BeginBlock(player);
    player.velocity = '0 0 0';
    setorigin(bv_ball, '16 0 92' + across * 12);
    bv_ball.velocity = '-170 0 -18';
    BV_Animate(player);
    BV_Assert("one-hand-reaches-before-contact", player.bv_anim_clip == solo &&
        player.frame == player.weaponframe && !player.bv_block_contacted);
    hit = '8 0 92' + across * 11;
    BV_Assert("extended-hand-blocks-roll", BV_BlockSweep(player, hit, hit - '20 0 0', 0) &&
        bv_pad_hand == sign);
    hit = '8 0 92';
    BV_Assert("withdrawn-hand-cannot-block", !BV_BlockSweep(player, hit, hit - '20 0 0', 0));
    time = time + 0.27;
    BV_Animate(player);
    BV_Assert("trail-leg-sweeps-on-descent", player.frame == landing);
    time = time + 0.14;
    player.flags = player.flags | FL_ONGROUND;
    BV_Animate(player);
    BV_Assert("lateral-block-lands-staggered", player.frame == landing + 1 &&
        player.frame == player.weaponframe);

    old_left = attacker.bv_left_handed;
    attacker.bv_kind = BV_SPIKE;
    attacker.bv_depth = 0;
    attacker.angles_y = 180;
    attacker.bv_left_handed = sign < 0;
    attacker.bv_shot_target = '-80 0 3' - across * 92;
    bv_contact_velocity = '-300 0 -90' - across * 260;
    BV_Assert("bot-cut-thumb-up", BV_CutFinish(attacker) == 1);
    bv_contact_velocity = '-300 0 -90' + across * 260;
    BV_Assert("bot-away-thumb-down", BV_CutFinish(attacker) == -1);
    attacker.bv_shot_target_x = -220;
    BV_Assert("deep-angle-keeps-drive", !BV_CutFinish(attacker));
    attacker.bv_shot_target_x = -80;
    bv_contact_velocity = '-420 0 -80';
    BV_Assert("straight-drive-keeps-neutral-wrist", !BV_CutFinish(attacker));
    attacker.bv_left_handed = old_left;

    BV_BlockTestRally(player);
    bv_touch_team = -1;
    bv_touch_actor = bv_last_player = bv_partner;
    bv_touches = 1;
    BV_ResetActor(player, '-48 0 42');
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    player.velocity = across * 64;
    BV_BeginPreparation(player, 2);
    player.bv_aim = '-1 0 0';
    BV_ContactZone(player, player.origin);
    setorigin(bv_ball, bv_hand_position);
    BV_Contact(player, bv_ball.origin);
    BV_Animate(player);
    landing = BV_ANIM_JUMP_BACK_L;
    if (sign < 0) landing = BV_ANIM_JUMP_BACK_R;
    BV_Assert("airborne-back-set-keeps-dish", player.bv_kind == BV_SET &&
        player.frame == landing && bv_display_lane == BV_LANE_BACK && bv_touches == 2);
    time = time + 0.39;
    player.flags = player.flags | FL_ONGROUND;
    BV_Animate(player);
    BV_Assert("back-set-catches-drift", player.frame == landing + 4 && player.frame == player.weaponframe);
};

void(entity player, float step) BV_CheckShortServe =
{
    local float home, away;
    local entity server;
    home = bv_home_score; away = bv_away_score;
    bv_home_score = 2; bv_away_score = 0;
    bv_serving_team = 1;
    frametime = step;
    BV_MatchServe();
    server = bv_server;
    time = time + 0.8;
    BV_UpdateBots();
    BV_Assert("hop-two-hand-release", server.frame == BV_ANIM_HOP_SERVE &&
        server.frame == server.weaponframe && bv_toss_actor == server);
    BV_Assert("hop-short-toss", server.bv_serve_style == BV_JUMP_FLOAT && server.bv_serve_contact &&
        bv_toss_height > 78 && bv_toss_height < 86 && bv_toss_end < 0.7);
    time = time + BV_ServeTime(server) - BV_HopFlight() + 0.001;
    BV_UpdateBots();
    BV_Assert("hop-lifts-before-strike", !(server.flags & FL_ONGROUND) &&
        server.origin_x > BV_HALF_LENGTH && server.velocity_z > 0 &&
        server.velocity_z < BV_JumpSpeed() && server.bv_anim_clip == BV_ANIM_HOP_SERVE);
    time = time + BV_HopFlight();
    BV_Animate(server);
    BV_Assert("hop-firm-hand-at-contact", server.frame == BV_ANIM_HOP_SERVE + BV_ANIM_HOP_SERVE_COUNT - 1);
    BV_MatchContact(server);
    bv_holder = world;
    bv_ball_state = BV_LIVE;
    bv_serve_pending = FALSE;
    setorigin(bv_ball, '-145 0 94');
    bv_ball.velocity = '0 0 -65';
    BV_PlanBot(server, 1, TRUE);
    BV_PlanBot(bv_opponent1, 1, TRUE);
    BV_Assert("hop-server-defends-deep", server.bv_goal_x > 145 &&
        bv_serve_blocker == bv_opponent1 && bv_opponent1.bv_goal_x < 36);
    bv_home_score = home; bv_away_score = away;
};

void(entity player, float step, float sign) BV_CheckRescueChoices =
{
    local vector hit;
    frametime = step;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-140 0 24');
    player.velocity = '-30 0 0';
    setorigin(bv_ball, player.origin + '40 -4 59');
    bv_ball.velocity = '-240 0 -20';
    BV_BeginPreparation(player, 1);
    BV_Animate(player);
    BV_Assert("retreat-reads-overhead", player.bv_overhead_at > time &&
        player.bv_anim_clip == BV_ANIM_OVERHEAD_DIG);
    time = time + 0.20;
    BV_Animate(player);
    BV_ContactZone(player, bv_ball.origin);
    hit = bv_hand_position + '1 0 0' * bv_hand_radius;
    BV_Assert("retreat-reaches-high", player.frame == BV_ANIM_OVERHEAD_DIG + 2 &&
        hit_z > 70 && hit_x < player.origin_x);
    player.bv_armed_until = time + 0.1;
    if (sign > 0)
    {
        setorigin(bv_ball, hit);
        BV_Assert("overhead-physical-contact", BV_TryContacts(hit + '2 0 0', hit - '2 0 0') &&
            bv_last_player == player && bv_display_frame == player.frame);
    }
    else
    {
        hit_z = hit_z + 9;
        BV_Assert("overhead-miss-no-touch", !BV_TryContacts(hit + '2 0 0', hit - '2 0 0') &&
            bv_last_player != player);
    }
    time = time + 0.16;
    BV_Animate(player);
    BV_Assert("retreat-recovers-after-reach", player.frame >= BV_ANIM_OVERHEAD_DIG + 3 &&
        player.frame <= BV_ANIM_OVERHEAD_DIG + 5);

    BV_BlockTestRally(player);
    BV_ResetActor(player, '-145 0 24');
    setorigin(bv_ball, player.origin + '100 0 10');
    bv_ball.velocity = '-120 0 -70';
    BV_BeginPreparation(player, 1);
    BV_SetDiveDirection(player, '1 0 0');
    player.bv_dive_until = time + 0.48;
    player.bv_left_handed = sign < 0;
    time = time + 0.24;
    BV_Animate(player);
    BV_ContactZone(player, bv_ball.origin);
    hit = bv_hand_position + '0 0 1' * bv_hand_radius;
    BV_Assert("one-arm-dive-at-sand", player.frame == BV_ANIM_PANCAKE + 2 &&
        player.frame == player.weaponframe && hit_y * sign < -3 && hit_z < 10);
    player.bv_armed_until = time + 0.1;
    setorigin(bv_ball, hit);
    BV_Assert("pancake-palm-meets-ball", BV_TryContacts(hit + '0 0 1', hit - '0 0 1') &&
        bv_last_player == player && bv_display_frame == player.frame);
    time = time + 0.13;
    BV_Animate(player);
    BV_Assert("heels-lift-on-slide", player.frame == BV_ANIM_PANCAKE + 3);
    player.bv_left_handed = FALSE;
};

// The 10–15 minute sequences use real contact selection and ball sweeps.
// Exercise each side at both simulation rates via BV_CheckTransitions.
void(entity player, float step, float sign) BV_CheckTapeReplay =
{
    local vector hit;
    frametime = step;
    BV_BlockTestRally(player);
    player.bv_block_started = time - 0.31;
    setorigin(player, '-30 0 44');
    hit = '0 0 85.5';
    hit_y = sign * 6.5;
    BV_Assert("distal-forearm-sweep", BV_FindBlock(hit, hit - '12 0 0') &&
        fabs(bv_block_point_x + 3.95) < 0.08 && bv_block_hand == sign);
    hit_y = 0;
    BV_Assert("gap-between-wrists-stays-open", !BV_FindBlock(hit, hit - '12 0 0'));
    hit_y = sign * 14;
    BV_Assert("outside-wrist-misses", !BV_FindBlock(hit, hit - '12 0 0'));
    player.bv_anim_clip = BV_ANIM_SOLO_L;
    hit_y = -6;
    BV_Assert("lowered-wrist-cannot-block", !BV_FindBlock(hit, hit - '12 0 0'));

    BV_BlockTestRally(player);
    bv_touches = 1;
    bv_last_player.bv_kind = BV_PASS;
    player.bv_block_started = 0;
    player.bv_takeoff_at = time - 0.31;
    setorigin(bv_ball, '-12.5 0 104');
    bv_ball.velocity = '0 0 -175';
    BV_BeginBlock(player);
    BV_Animate(player);
    BV_Assert("read-falling-overpass", player.bv_redirect && player.frame == BV_ANIM_REDIRECT + 2 &&
        player.weaponframe == player.frame);
    BV_Assert("no-overpass-steal", !BV_FindBlock('2 0 104', '2 0 98'));
    BV_Assert("no-rising-overpass", !BV_FindBlock('-12.5 0 97', '-12.5 0 103'));
    BV_Assert("meet-overpass-at-fingertips", BV_FindBlock(bv_ball.origin, '-12.5 0 98') &&
        fabs(bv_block_point_z - 101.2) < 0.08 && !bv_block_hand);
    if (bv_block_actor == player) BV_BlockContact(bv_ball.velocity);
    BV_DrawContact();
    BV_Assert("overpass-camera-contact", bv_display_actor == player && bv_display_frame == player.frame &&
        vlen(bv_display_view.origin - BV_ViewContactPoint(0)) < 0.1 && bv_display_world.origin == bv_ball.origin);
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("overpass-wrists-turn-down", bv_ball.velocity_x > 100 && bv_ball.velocity_z < -40 &&
        player.frame >= BV_ANIM_REDIRECT + 3 && player.frame <= BV_ANIM_REDIRECT + 4 &&
        bv_touches == 1 && !BV_FindBlock('-12.5 0 104', '-12.5 0 98'));
};

void(entity player, float step, float sign) BV_CheckCornerReplay =
{
    local vector hit, across;
    local float rise, seam;
    local entity runner;
    frametime = step;
    across = '0 1 0' * sign;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-162 0 24' + across * 78);
    bv_last_player.bv_kind = BV_SERVE;
    bv_touches = 0;
    hit = '-141 0 34' + across * 93;
    setorigin(bv_ball, hit);
    bv_ball.velocity = '-210 0 -88';
    player.velocity = across * 90;
    BV_BeginPreparation(player, 1);
    BV_ContactZone(player, hit);
    BV_Contact(player, hit);
    BV_Animate(player);
    rise = BV_ANIM_RISE_L; seam = BV_ANIM_SEAM_L;
    if (sign < 0) { rise = BV_ANIM_RISE_R; seam = BV_ANIM_SEAM_R; }
    BV_Assert("wide-receive-joined-through-touch", player.frame == seam && bv_display_frame == seam);
    time = time + 0.23;
    BV_Animate(player);
    BV_Assert("outside-hand-braces", player.frame == rise && player.weaponframe == rise);
    time = time + 0.34;
    BV_Animate(player);
    BV_Assert("outside-leg-gathers", player.frame >= rise + 3 && player.frame < rise + BV_ANIM_RISE_L_COUNT);

    BV_BlockTestRally(player);
    BV_ResetActor(player, '-78 0 24' + across * 86);
    bv_touch_actor = bv_last_player = bv_partner;
    bv_touch_team = -1; bv_touches = 1;
    hit = player.origin + '9 0 33';
    setorigin(bv_ball, hit);
    bv_ball.velocity = '-80 0 -120';
    player.velocity = '-65 0 0';
    BV_BeginPreparation(player, 2);
    BV_ContactZone(player, hit);
    BV_Contact(player, hit);
    BV_Animate(player);
    BV_Assert("retreat-keeps-dish", player.frame == BV_ANIM_STEP_SET && bv_display_lane == BV_LANE_FRONT);
    time = time + 0.26;
    BV_Animate(player);
    BV_Assert("retreat-steps-through", player.frame == BV_ANIM_STEP_SET + 2 && player.weaponframe == player.frame);

    BV_BlockTestRally(player);
    runner = bv_opponent1;
    BV_ResetActor(runner, '219 0 24');
    bv_touch_actor = bv_last_player = player;
    bv_touch_team = -1; bv_touches = 3;
    runner.bv_plan_kind = BV_PASS;
    runner.bv_shot_target = '100 0 69';
    runner.bv_shot_apex = 154;
    runner.v_angle_y = runner.angles_y = 0;
    hit = runner.origin + BV_ReboundPoint(BV_ANIM_DIVE + 8, FALSE);
    setorigin(bv_ball, hit);
    bv_ball.velocity = '68 0 -104';
    BV_BeginPreparation(runner, 1);
    BV_SetDiveDirection(runner, '1 0 0');
    runner.bv_dive_until = time + 0.20;
    runner.bv_armed_until = time + 0.12;
    BV_ContactZone(runner, hit);
    BV_Contact(runner, hit);
    BV_Animate(runner);
    BV_Assert("deep-dig-starts-on-platform", runner.frame == BV_ANIM_SKID && bv_display_frame == BV_ANIM_DIVE + 8);
    while (time < runner.bv_last_contact + 0.31)
    {
        time = time + step;
        BV_MoveBot(runner);
    }
    BV_Assert("slide-carries-beyond-end", runner.origin_x > BV_HALF_LENGTH &&
        runner.origin_x < 268 && bv_touches == 1 && bv_touch_actor == runner);
    time = time + 0.12;
    BV_FinishBotDive(runner);
    BV_Animate(runner);
    BV_Assert("corner-save-recovers", runner.bv_anim_clip == BV_ANIM_GETUP && !runner.bv_dive_until);
};

void(entity player, float step, float sign) BV_CheckRunningReplay =
{
    local entity setter, hitter;
    local vector hit;
    frametime = step;
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-174 0 24');
    setter = bv_opponent1; hitter = bv_opponent2;
    BV_ResetActor(setter, '58 0 24');
    bv_touch_actor = bv_last_player = hitter;
    hitter.bv_kind = BV_PASS;
    bv_touches = 1;
    setorigin(bv_ball, '41 0 119');
    bv_ball.velocity = '0 0 0';
    setter.velocity = '-75 0 0';
    BV_PlanBot(setter, 1, TRUE);
    BV_Animate(setter);
    BV_Assert("moving-on-two-shows-swing", setter.bv_early_swing && setter.bv_on_two == BV_SPIKE &&
        setter.bv_anim_clip == BV_ANIM_TAKEOFF && setter.frame == setter.weaponframe);

    BV_BlockTestRally(player);
    BV_ResetActor(setter, '56 0 24' - '0 40 0' * sign);
    BV_ResetActor(hitter, '75 0 24');
    bv_touch_actor = bv_last_player = hitter;
    hitter.bv_kind = BV_PASS;
    bv_touches = 1;
    setorigin(bv_ball, '58 0 89');
    bv_ball.velocity = '0 92 -20' * sign;
    bv_ball.velocity_z = -20;
    BV_PlanBot(setter, 1, TRUE);
    BV_PlanBot(hitter, 1, TRUE);
    BV_Assert("lateral-bump-in-stride", setter.bv_bump_lane == sign &&
        setter.bv_plan_kind == BV_PASS && !setter.bv_chase_bump && setter.bv_shot_target_y * sign > 45);
    BV_Assert("hitter-loops-behind-runner", hitter.bv_goal_x > setter.bv_goal_x + 30 &&
        hitter.bv_goal_y * sign > 35);
    setter.velocity = '0 100 0' * sign;
    hit = setter.origin + '0 23 0' * sign + '0 0 14';
    setorigin(bv_ball, hit);
    BV_ContactZone(setter, hit);
    BV_Contact(setter, hit);
    BV_Animate(setter);
    BV_Assert("bump-continues-through-release", setter.frame == BV_ANIM_RUNNING_BUMP &&
        bv_touches == 2 && setter.bv_slide_velocity_y * sign > 65);
};

void(entity player, float step) BV_CheckEndChange =
{
    local float home, away, goal;
    local vector last, partner, first, second;
    frametime = step;
    home = bv_home_score; away = bv_away_score; goal = bv_match_goal;
    bv_match_goal = 21;
    BV_BlockTestRally(player);
    bv_home_score = 3; bv_away_score = 3;
    BV_MatchPoint(-1, "BALL DOWN");
    time = bv_match_next + step;
    BV_UpdateMatch();
    time = time + 3;
    BV_UpdateMatch();
    BV_Assert("end-change-is-dead", bv_change_at && !BV_MatchEligible(player, player.origin) &&
        bv_ball_state == BV_DEAD && player.frame >= BV_ANIM_DUCK &&
        player.frame < BV_ANIM_DUCK + BV_ANIM_DUCK_COUNT && player.view_ofs_z < 15);
    BV_Assert("separate-crossing-lanes", fabs(player.origin_x) < 1 &&
        vlen(player.origin - bv_opponent1.origin) > 38 && vlen(bv_partner.origin - bv_opponent2.origin) > 38);
    time = bv_change_at + 6 - step;
    BV_UpdateMatch();
    last = player.origin; partner = bv_partner.origin;
    first = bv_opponent1.origin; second = bv_opponent2.origin;
    time = bv_change_at + 6 + step;
    BV_UpdateMatch();
    BV_Assert("walk-into-serve-marks", vlen(player.origin - last) < 1 && vlen(bv_partner.origin - partner) < 1 &&
        vlen(bv_opponent1.origin - first) < 1 && vlen(bv_opponent2.origin - second) < 1);
    BV_Assert("same-server-opposite-baseline", !bv_change_at && bv_server == player &&
        bv_ends_reversed && bv_score_server == -1 && bv_serving_team == 1 &&
        player.origin_x > BV_HALF_LENGTH && player.v_angle_y == 180 && player.view_ofs_z == 27);
    BV_MatchContact(player);
    bv_serve_pending = FALSE;
    BV_Assert("reversed-receiver-and-eligibility", BV_SelectReceiver(-1, bv_opponent1.origin) == bv_opponent1 &&
        BV_MatchEligible(bv_partner, '20 5 50') && !BV_MatchEligible(player, '-20 5 50'));
    bv_live_time = 0;
    BV_MatchLanding('-72 0 3.4');
    BV_Assert("score-stays-with-shirts", bv_home_score == 5 && bv_away_score == 3 && bv_serving_team == 1);
    bv_home_score = 7; bv_away_score = 6;
    bv_match_phase = BV_MATCH_RALLY;
    BV_MatchPoint(-1, "BALL DOWN");
    time = bv_match_next + step;
    BV_UpdateMatch();
    time = bv_change_at + 6 - step;
    BV_UpdateMatch();
    last = player.origin; second = bv_opponent2.origin;
    time = bv_change_at + 6 + step;
    BV_UpdateMatch();
    BV_Assert("walk-back-into-serve-marks", vlen(player.origin - last) < 1 && vlen(bv_opponent2.origin - second) < 1);
    BV_Assert("second-switch-restores-formation", !bv_ends_reversed && bv_server == bv_opponent2 &&
        player.origin_x < 0 && bv_server.origin_x > BV_HALF_LENGTH && bv_score_server == 1);
    bv_home_score = 20; bv_away_score = 7;
    bv_match_phase = BV_MATCH_RALLY;
    BV_MatchPoint(-1, "BALL DOWN");
    time = time + 3;
    BV_UpdateMatch();
    BV_Assert("no-switch-after-winning-point", bv_match_phase == BV_MATCH_OVER && !bv_change_at);
    bv_match_goal = goal; bv_home_score = home; bv_away_score = away;
    bv_serving_team = 1;
    BV_MatchServe();
};

// Ostrava 15–20. Replay both directions at independent server rates.
void(entity player, float step, float sign) BV_CheckHighPlatforms =
{
    local float twist, spill, slide;
    local vector hit, offset, before;
    frametime = step;
    twist = BV_ANIM_TWIST_L; spill = BV_ANIM_SPILL_L; slide = BV_ANIM_SLIDE_L;
    if (sign < 0) { twist = BV_ANIM_TWIST_R; spill = BV_ANIM_SPILL_R; slide = BV_ANIM_SLIDE_R; }
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-105 0 24');
    BV_BeginPreparation(player, 1);
    player.bv_armed_until = time + 0.2;
    hit = player.origin + BV_ReboundPoint(twist, FALSE);
    setorigin(bv_ball, hit + '4 0 0');
    bv_ball.velocity = '-520 0 0';
    BV_Assert("drive-meets-high-platform", BV_TryContacts(bv_ball.origin, hit - '2 0 0') &&
        bv_display_frame == twist && bv_touches == 1 && bv_last_player == player);
    BV_Animate(player);
    BV_Assert("turn-starts-joined", player.frame == twist && player.weaponframe == twist);
    time = time + 0.21;
    BV_Animate(player);
    BV_Assert("turn-releases-on-one-knee", player.frame == twist + 2 && player.weaponframe == player.frame);
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-105 0 24');
    BV_BeginPreparation(player, 1);
    player.bv_armed_until = time + 0.2;
    setorigin(bv_ball, hit + '0 7 0' * sign - '5 0 0');
    bv_ball.velocity = '-520 0 0';
    BV_Assert("flinch-is-not-a-touch", !BV_TryContacts(bv_ball.origin, bv_ball.origin - '3 0 0') &&
        player.bv_flinch_at == time && bv_ball.velocity_x == -520 && bv_touches == 3);
    BV_Animate(player);
    BV_Assert("flinch-turns-toward-drive", player.bv_anim_clip == twist);

    BV_BlockTestRally(player);
    BV_ResetActor(player, '-103 0 24');
    bv_touch_actor = bv_last_player = bv_partner;
    bv_touch_team = -1; bv_touches = 1;
    BV_BeginPreparation(player, 1);
    player.bv_armed_until = time + 0.2;
    hit = player.origin + BV_ReboundPoint(BV_ANIM_CHEST_BUMP, FALSE);
    setorigin(bv_ball, hit + '0 0 2');
    bv_ball.velocity = '0 0 -90';
    BV_Assert("level-bump-second-touch", BV_TryContacts(bv_ball.origin, hit - '0 0 1') &&
        bv_display_frame == BV_ANIM_CHEST_BUMP && bv_touches == 2 && player.bv_kind == BV_PASS);
    BV_Animate(player);
    time = time + 0.21;
    BV_Animate(player);
    BV_Assert("level-bump-lifts-and-opens", player.frame == BV_ANIM_CHEST_BUMP + 2 &&
        player.weaponframe == player.frame && bv_ball.velocity_z > 0);
    BV_BlockTestRally(player);
    BV_ResetActor(bv_opponent2, '104 0 24');
    bv_touches = 1; bv_last_player.bv_kind = BV_PASS;
    setorigin(bv_ball, '86 0 58');
    bv_ball.velocity = '0 0 -40';
    BV_PlanBot(bv_opponent2, 1, TRUE);
    BV_Assert("balanced-bot-bumps-high", bv_opponent2.bv_rescue_frame == BV_ANIM_CHEST_BUMP &&
        bv_opponent2.bv_plan_kind == BV_PASS && bv_opponent2.bv_shot_target_x > 0);

    BV_BlockTestRally(player);
    BV_ResetActor(player, '-104 0 24');
    BV_SetDiveDirection(player, '0 1 0' * sign);
    player.bv_dive_until = time + 0.48;
    time = time + 0.28;
    BV_Animate(player);
    BV_Assert("spill-waits-until-miss", !player.bv_spill && player.frame == slide + 6);
    before = bv_ball.velocity;
    time = time + 0.17;
    BV_Animate(player);
    BV_Assert("miss-takes-forearm", player.frame == spill && player.weaponframe == spill &&
        bv_ball.velocity == before && bv_touches == 3);
    time = time + 0.12;
    BV_Animate(player);
    BV_Assert("miss-gathers-leg", player.frame == spill + 1);
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("miss-finishes-on-palm", player.frame == spill + 2);
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-104 0 24');
    BV_SetDiveDirection(player, '0 1 0' * sign);
    player.bv_dive_until = time + 0.48;
    time = time + 0.26;
    BV_BeginPreparation(player, 1);
    offset = BV_ReboundPoint(slide + 6, FALSE);
    hit = player.origin + offset;
    setorigin(bv_ball, hit);
    BV_ContactZone(player, hit);
    BV_Contact(player, hit);
    time = time + 0.20;
    BV_Animate(player);
    BV_Assert("save-still-braces-on-palm", !player.bv_spill && player.bv_anim_clip == slide && bv_touches == 1);
};

void(entity player, float step, float sign) BV_CheckJoust =
{
    local entity rival;
    local vector start, finish, exit;
    frametime = step;
    BV_BlockTestRally(player);
    bv_touches = 1;
    bv_last_player.bv_kind = BV_PASS;
    start = '0 0 96';
    finish = '0 0 91';
    setorigin(bv_ball, start);
    bv_ball.velocity = '0 0 -70';
    player.bv_block_started = time - 0.32;
    rival = bv_opponent2;
    BV_ResetActor(rival, '22 0 24');
    BV_Assert("no-unopposed-joust", !BV_TryJoust(start, finish));
    setorigin(rival, '22 0 44');
    rival.flags = rival.flags - (rival.flags & FL_ONGROUND);
    rival.bv_takeoff_at = time - 0.12;
    BV_BeginBlock(rival);
    BV_Assert("late-press-does-not-contest", !BV_TryJoust(start, finish));
    rival.bv_block_started = time - 0.31;
    BV_Assert("no-contest-under-tape", !BV_TryJoust('0 0 79', '0 0 76'));
    setorigin(rival, '22 7 44');
    BV_Assert("separated-hands-miss", !BV_TryJoust(start, finish));
    setorigin(rival, '22 0 44');
    player.velocity_z = sign * 10;
    BV_Animate(rival); BV_Animate(player);
    BV_Assert("opposed-palms-at-tape", player.frame == BV_ANIM_JOUST && rival.frame == player.frame &&
        rival.weaponframe == player.frame);
    BV_Assert("one-joust-exit", BV_TryJoust(start, finish) && bv_ball.velocity_x * sign > 35 &&
        bv_ball.velocity_z < 0 && !bv_touches && bv_ball.origin_z > BV_NET_HEIGHT);
    exit = bv_ball.velocity;
    BV_DrawContact();
    BV_Assert("joust-contact-on-camera", bv_display_frame == BV_ANIM_JOUST && bv_display_actor == player &&
        vlen(bv_display_view.origin - BV_ViewContactPoint(0)) < 0.1);
    BV_Assert("no-joust-double-bounce", !BV_TryJoust(start, finish) && !BV_FindBlock(start, finish) &&
        bv_ball.velocity == exit && rival.bv_contact_latched && player.bv_contact_latched);
    time = time + 0.105;
    BV_Animate(rival); BV_Animate(player);
    BV_Assert("joust-wrists-yield-in-order", (player.frame - rival.frame) * sign == -1 &&
        rival.weaponframe == rival.frame && player.weaponframe == player.frame);
    time = time + 0.16;
    BV_Animate(rival); BV_Animate(player);
    BV_Assert("joust-pulls-clear", player.frame == BV_ANIM_JOUST + 2 && player.frame == rival.frame);
};

void(entity player, float step, float sign) BV_CheckSecondEffort =
{
    local entity hitter, front;
    local vector goal;
    local float clip, elapsed, cross;
    BV_BlockTestRally(player);
    frametime = step;
    bv_serve_blocker = world;
    BV_ResetActor(bv_partner, '-150 0 24');
    bv_touches = 1;
    bv_last_player.bv_kind = BV_PASS;
    hitter = bv_opponent2;
    BV_ResetActor(hitter, '38 0 24' + '0 12 0' * sign);
    hitter.flags = hitter.flags - (hitter.flags & FL_ONGROUND);
    hitter.velocity_y = 64 * sign;
    setorigin(bv_ball, '33 0 106' + '0 12 0' * sign);
    bv_ball.velocity = '0 0 -35';
    bv_ball_spin = '0 0 0';
    player.bv_block_started = 0;
    BV_BeginBlock(player);
    BV_Animate(player);
    clip = BV_ANIM_SOLO_L;
    if (sign < 0) clip = BV_ANIM_SOLO_R;
    BV_Assert("jump-set-draws-one-hand", player.bv_anim_clip == clip && player.frame == player.weaponframe &&
        !BV_FindBlock('33 0 106', '25 0 102'));
    hitter.bv_on_two = BV_SET;
    BV_PlanDefense(-1);
    goal = bv_partner.bv_goal;
    BV_Assert("cover-reads-jumping-setter", goal_x == -156 && fabs(goal_y - sign * 15.92) < 0.1);
    hitter.bv_on_two = BV_SPIKE;
    BV_PlanDefense(-1);
    BV_Assert("read-ignores-private-choice", bv_partner.bv_goal == goal);
    hitter.velocity_y = -64 * sign;
    BV_PlanDefense(-1);
    BV_Assert("read-follows-lateral-plant", bv_partner.bv_goal_y * sign < -30);
    hitter.flags = hitter.flags | FL_ONGROUND;
    BV_PlanDefense(-1);
    BV_Assert("no-early-read-on-ground", !bv_partner.bv_defense_role);

    BV_ResetActor(player, '-154 52 24');
    front = bv_partner;
    BV_ResetActor(front, '-22 0 42');
    front.flags = front.flags - (front.flags & FL_ONGROUND);
    front.bv_takeoff_at = time - 0.6;
    BV_BeginBlock(front);
    BV_Animate(front);
    bv_touches = 2;
    bv_last_player.bv_kind = BV_SET;
    setorigin(bv_ball, '42 0 135' + '0 46 0' * sign);
    bv_ball.velocity = '0 0 10';
    front.bv_jump_ready = time + 0.5;
    BV_PlanDefense(-1);
    BV_Assert("first-block-holds-its-lane", front.bv_goal_y == 0 && front.bv_first_block && !front.bv_replant_at);
    setorigin(front, '-22 0 24');
    front.flags = front.flags | FL_ONGROUND;
    front.bv_block_contacted = TRUE;
    BV_ReplantBlock(front);
    BV_Assert("no-second-jump-after-touch", !front.bv_replant_at);
    front.bv_block_contacted = FALSE;
    BV_PlanBot(front, -1, TRUE);
    BV_PlanDefense(-1);
    BV_MoveBot(front);
    BV_Assert("replant-absorbs-first-landing", front.bv_replant_at == time && front.bv_anim_clip == BV_ANIM_LAND &&
        front.bv_jump_ready >= time + 0.18 && front.origin_y == 0);
    elapsed = cross = 0;
    while (elapsed < 0.55 && (front.flags & FL_ONGROUND))
    {
        elapsed = elapsed + step;
        time = time + step;
        BV_PlanDefense(-1);
        BV_MoveBot(front);
        if (front.bv_anim_clip == BV_ANIM_CROSS_L || front.bv_anim_clip == BV_ANIM_CROSS_R)
            cross = TRUE;
    }
    BV_Assert("cross-before-second-plant", cross && fabs(front.origin_y - sign * 46) < 9 &&
        (front.flags & FL_ONGROUND));
    setorigin(bv_ball, '42 0 101' + '0 46 0' * sign);
    bv_ball.velocity_z = -80;
    BV_PlanDefense(-1);
    BV_Assert("late-close-stays-down", front.flags & FL_ONGROUND);
    setorigin(bv_ball, '42 0 110' + '0 46 0' * sign);
    bv_ball.velocity_z = -16;
    BV_PlanDefense(-1);
    BV_Assert("jump-again-in-new-lane", !(front.flags & FL_ONGROUND) && front.bv_block_started == time &&
        front.velocity_z > 0 && !front.bv_first_block && !front.bv_replant_at &&
        !BV_FindBlock('12 0 92' + '0 46 0' * sign, '-12 0 92' + '0 46 0' * sign));
};

void(entity player, float step, float sign) BV_CheckQuickCover =
{
    local entity runner, hitter;
    local vector goal;
    local float age, next_plan, height;
    BV_BlockTestRally(player);
    frametime = step;
    runner = bv_opponent1;
    hitter = bv_opponent2;
    BV_ResetActor(runner, '140 0 24' + '0 60 0' * sign);
    BV_ResetActor(hitter, '38 0 44' + '0 12 0' * sign);
    runner.bv_getup_at = time - 0.4;
    runner.bv_recover_until = time + 0.27;
    bv_touches = 1;
    runner.bv_kind = BV_PASS;
    setorigin(bv_ball, '42 0 112' + '0 12 0' * sign);
    bv_ball.velocity = '0 0 -30';
    bv_ball_spin = '0 0 0';
    BV_PlanBot(runner, 1, TRUE);
    BV_Assert("no-crowding-grounded-setter", !runner.bv_scramble_until);
    hitter.flags = hitter.flags - (hitter.flags & FL_ONGROUND);
    BV_PlanBot(runner, 1, TRUE);
    goal = runner.bv_goal;
    BV_MoveBot(runner);
    BV_Assert("dig-to-inside-cover", runner.bv_covering && runner.bv_scramble_until > time &&
        goal_x == 86 && goal_y == -22 * sign && runner.bv_anim_clip == BV_ANIM_GETUP);
    time = time + 0.11;
    BV_MoveBot(runner);
    BV_Assert("scramble-keeps-recovery", runner.origin_x < 140 && runner.velocity_y * sign < 0 &&
        runner.bv_anim_clip != BV_ANIM_GETUP && runner.bv_recover_until > time && !runner.bv_preparing);
    bv_touches = 2;
    bv_touch_actor = bv_last_player = hitter;
    hitter.bv_kind = BV_SPIKE;
    if (sign < 0) hitter.bv_kind = BV_ROLL;
    BV_PlanBot(runner, 1, TRUE);
    BV_Assert("cover-through-contact-on-two", runner.bv_goal == goal && runner.bv_covering);
    time = time + 0.5;
    BV_PlanBot(runner, 1, TRUE);
    BV_Assert("release-quick-cover", !runner.bv_scramble_until);

    BV_BlockTestRally(player);
    BV_ResetActor(player, '-154 52 24');
    BV_ResetActor(bv_partner, '-22 0 24');
    BV_ResetActor(hitter, '22 0 24');
    bv_serve_blocker = world;
    bv_touches = 1;
    bv_last_player.bv_kind = BV_PASS;
    setorigin(bv_ball, '0 0 108');
    bv_ball.velocity = '0 0 -10';
    bv_ball_spin = '0 0 0';
    BV_PlanDefense(-1);
    BV_PlanDefense(1);
    BV_Assert("both-sides-go-to-tape", bv_partner.bv_block_started == time && hitter.bv_block_started == time &&
        !(bv_partner.flags & FL_ONGROUND) && !(hitter.flags & FL_ONGROUND) && !bv_touch_actor.bv_blocking);
    // The VM runs all of these frames in one tick. Supply the two jumps,
    // leaving replanning, ball integration and the hand sweep live.
    bv_accumulator = age = 0;
    next_plan = 0.08;
    while (age < 0.42 && !hitter.bv_joust_at)
    {
        time = time + step;
        age = age + step;
        height = BV_JumpSpeed() * age - 0.5 * autocvar_bv_gravity * age * age;
        setorigin(hitter, '22 0 24' + '0 0 1' * height);
        setorigin(bv_partner, '-22 0 24' + '0 0 1' * height);
        hitter.velocity_z = bv_partner.velocity_z = BV_JumpSpeed() - autocvar_bv_gravity * age;
        if (age + 0.0001 >= next_plan)
        {
            BV_PlanBot(bv_partner, -1, TRUE);
            BV_PlanBot(runner, 1, TRUE);
            BV_PlanBot(hitter, 1, FALSE);
            BV_PlanDefense(-1);
            BV_PlanDefense(1);
            next_plan = next_plan + 0.08;
        }
        BV_Animate(hitter);
        BV_Animate(bv_partner);
        BV_UpdateBall();
    }
    BV_Assert("live-drop-meets-both-presses", hitter.bv_joust_at == time && bv_partner.bv_joust_at == time &&
        hitter.frame == BV_ANIM_JOUST && bv_partner.frame == hitter.frame && !bv_touches && bv_ball.velocity_x > 0);
};

// Ostrava 20–25. Repeat with reversed lateral motion and a different tick rate.
void(entity player, float step, float sign) BV_CheckReadAndOpen =
{
    local entity front, setter;
    local vector goal;
    BV_BlockTestRally(player);
    frametime = step;
    bv_serve_blocker = world;
    BV_ResetActor(player, '-155 0 24');
    front = bv_partner;
    setter = bv_opponent2;
    BV_ResetActor(front, '-22 0 24');
    BV_ResetActor(setter, '39 0 44');
    setter.flags = setter.flags - (setter.flags & FL_ONGROUND);
    BV_ResetActor(bv_opponent1, '69 0 24' + '0 74 0' * sign);
    bv_last_player.bv_kind = BV_PASS;
    bv_touches = 1;
    setorigin(bv_ball, '36 0 108');
    bv_ball.velocity = '0 0 -32';
    bv_ball_spin = '0 0 0';
    setter.bv_anim_clip = BV_ANIM_SET_LOAD;
    setter.bv_on_two = BV_SET;
    BV_PlanDefense(-1);
    BV_Animate(front);
    goal = front.bv_goal;
    BV_Assert("stay-low-between-threats", front.bv_hedge && goal_y * sign > 16 &&
        (front.flags & FL_ONGROUND) && front.frame == BV_ANIM_BLOCK_LOAD + 3);
    setter.bv_on_two = BV_SPIKE;
    BV_PlanDefense(-1);
    BV_Assert("hedge-ignores-hidden-swing", front.bv_goal == goal && !front.bv_block_started);
    setter.bv_anim_clip = BV_ANIM_ATTACK_SWING;
    BV_PlanDefense(-1);
    BV_Assert("visible-swing-draws-block", !front.bv_hedge && front.bv_block_started == time);

    // A landed blocker can move out behind a high dig, then close back in.
    bv_touch_actor = bv_last_player = player;
    bv_touch_team = -1;
    player.bv_kind = BV_PASS;
    BV_ResetActor(setter, '152 0 24');
    time = time + 0.72;
    front.flags = front.flags | FL_ONGROUND;
    front.velocity = '0 0 0';
    setorigin(bv_ball, '-40 0 145' + '0 16 0' * sign);
    bv_ball.velocity = '0 0 92';
    BV_PlanBot(front, -1, TRUE);
    BV_Assert("open-off-missed-block", front.bv_transition && front.bv_goal_x < -74 &&
        (front.flags & FL_ONGROUND) && front.bv_on_two == BV_SPIKE);
    goal = front.bv_goal;
    BV_MoveBot(front);
    BV_Assert("retreat-before-approach", front.velocity_x < 0 && front.bv_goal == goal && front.bv_early_swing);
    time = time + 0.42;
    setorigin(front, goal);
    setorigin(bv_ball, '-40 0 139' + '0 16 0' * sign);
    bv_ball.velocity_z = -24;
    BV_PlanBot(front, -1, TRUE);
    BV_Assert("close-from-behind-dig", front.bv_goal_x > goal_x + 18 && front.bv_goal_x < -40);
    setorigin(front, front.bv_goal);
    setorigin(bv_ball, '-40 0 119' + '0 16 0' * sign);
    bv_ball.velocity_z = 0;
    BV_PlanBot(front, -1, TRUE);
    BV_Assert("transition-attacks-on-two", front.velocity_z > 0 && !(front.flags & FL_ONGROUND) &&
        front.bv_on_two == BV_SPIKE && !front.bv_block_started);
};

void(entity player, float step, float sign) BV_CheckKneelingSets =
{
    local entity runner;
    local vector hit, before;
    local float elapsed;
    BV_BlockTestRally(player);
    frametime = step;
    runner = bv_opponent2;
    BV_ResetActor(bv_opponent1, '146 0 24');
    BV_ResetActor(runner, '61 0 24' + '0 99 0' * sign);
    bv_last_player.bv_kind = BV_PASS;
    bv_touches = 1;
    runner.bv_bump_lane = sign;
    runner.velocity = '0 146 0' * sign;
    runner.angles_y = runner.bv_body_yaw = runner.v_angle_y = 90 * sign;
    runner.bv_plan_kind = BV_PASS;
    BV_BeginPreparation(runner, 1);
    hit = runner.origin + '0 24 0' * sign + '0 0 14';
    setorigin(bv_ball, hit);
    BV_ContactZone(runner, hit);
    BV_Contact(runner, hit);
    BV_Animate(runner);
    before = runner.origin;
    BV_Assert("long-bump-keeps-platform", runner.bv_bump_slide && runner.frame == BV_ANIM_RUNNING_BUMP &&
        bv_touches == 2);
    elapsed = 0;
    while (elapsed < 0.31)
    {
        time = time + step;
        elapsed = elapsed + step;
        BV_MoveBot(runner);
    }
    BV_Assert("bump-glides-across-line", runner.bv_anim_clip == BV_ANIM_BUMP_SLIDE &&
        (runner.origin_y - before_y) * sign > 20 && fabs(runner.origin_y) > BV_HALF_WIDTH && runner.origin_x >= 30 && runner.velocity_y * sign > 0);
    time = time + 0.22;
    BV_MoveBot(runner);
    BV_Assert("knee-slide-brakes", fabs(runner.velocity_y) < 2 && bv_touches == 2);
    BV_BlockTestRally(player);
    BV_ResetActor(runner, '108 0 24');
    bv_touches = 1;
    bv_last_player.bv_kind = BV_PASS;
    setorigin(bv_ball, '88 0 46');
    bv_ball.velocity = '0 0 -40';
    BV_PlanBot(runner, 1, TRUE);
    BV_Assert("two-knee-bot-selection", runner.bv_rescue_frame == BV_ANIM_DOUBLE_KNEE &&
        runner.bv_plan_kind == BV_PASS);
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-108 0 24');
    bv_touch_actor = bv_last_player = bv_partner;
    bv_touch_team = -1;
    bv_touches = 1;
    BV_BeginPreparation(player, 1);
    player.bv_armed_until = time + 0.2;
    hit = player.origin + BV_ReboundPoint(BV_ANIM_DOUBLE_KNEE, FALSE);
    setorigin(bv_ball, hit + '0 0 2');
    bv_ball.velocity = '0 0 -76';
    BV_Assert("two-knee-forearm-contact", BV_TryContacts(bv_ball.origin, hit - '0 0 1') &&
        player.bv_rescue_frame == BV_ANIM_DOUBLE_KNEE && bv_display_frame == BV_ANIM_DOUBLE_KNEE &&
        bv_touches == 2 && bv_ball.velocity_z > 0);
    time = time + 0.22;
    BV_Animate(player);
    BV_Assert("kneeling-lift-stays-joined", player.frame == BV_ANIM_DOUBLE_KNEE + 1 &&
        player.frame == player.weaponframe);
    time = time + 0.22;
    BV_Animate(player);
    BV_Assert("kneeling-lift-opens", player.frame == BV_ANIM_DOUBLE_KNEE + 2 && bv_touches == 2);
};

void(entity player, float step, float sign) BV_CheckBrushChase =
{
    local vector start, finish, hit;
    local float fly;
    BV_BlockTestRally(player);
    frametime = step;
    start = '30 0 99.2' + '0 7 0' * sign;
    finish = start - '60 0 0';
    BV_Assert("graze-only-on-upper-edge", BV_FindBlock(start, finish) && bv_block_graze > 0.6 &&
        bv_block_hand == sign);
    BV_BlockContact('-480 0 -15');
    BV_Assert("brush-carries-behind-block", bv_ball.velocity_x < -90 && bv_ball.velocity_z > 0 &&
        bv_touches == 1 && bv_touch_was_block && !BV_FindBlock(start, finish));
    BV_BlockTestRally(player);
    BV_Assert("above-graze-clears", !BV_FindBlock(start + '0 0 3', finish + '0 0 3'));
    BV_Assert("palm-clears-graze", BV_FindBlock('30 0 94', '-30 0 94') && !bv_block_graze);
    BV_BlockContact('-480 0 -15');
    BV_Assert("palm-still-stuffs", bv_ball.velocity_x > 0 && bv_ball.velocity_z < 0);

    BV_ResetActor(player, '-185 0 24');
    bv_touch_actor = bv_last_player = bv_partner;
    bv_partner.bv_kind = BV_BLOCK;
    BV_BeginPreparation(player, 1);
    fly = BV_ANIM_FLY_L;
    if (sign < 0) fly = BV_ANIM_FLY_R;
    setorigin(bv_ball, player.origin + '80 0 43' + '0 8 0' * sign);
    bv_ball.velocity = '0 0 -76';
    BV_SetDiveDirection(player, '1 0 0');
    player.bv_dive_until = time + 0.48;
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    time = time + 0.22;
    player.bv_armed_until = time + 0.15;
    BV_Animate(player);
    BV_Assert("raise-one-hand-on-chase", player.bv_flying == fly && player.frame == fly &&
        player.weaponframe == fly && !player.bv_pancake);
    hit = player.origin + BV_ReboundPoint(fly, FALSE);
    start = hit + '0 0 2' + '0 11 0' * sign;
    setorigin(bv_ball, start);
    BV_Assert("raised-dive-rejects-miss", !BV_TryContacts(start, start - '0 0 5') && bv_touches == 1);
    setorigin(bv_ball, hit + '0 0 2');
    BV_Assert("raised-dive-meets-palm", BV_TryContacts(bv_ball.origin, hit - '0 0 2') &&
        bv_display_frame == fly && bv_touches == 2 && player.bv_kind == BV_PASS);
    time = time + 0.12;
    BV_Animate(player);
    BV_Assert("flying-dig-heel-kick", player.frame == fly + 1 && player.bv_recover_until > time);
    time = time + 0.11;
    BV_Animate(player);
    BV_Assert("flying-dig-lands-prone", player.frame == fly + 2 && player.weaponframe == player.frame);
    time = player.bv_dive_until + 0.03;
    BV_Animate(player);
    BV_Assert("flying-dig-no-second-kick", player.frame == fly + 2);

    BV_BlockTestRally(player);
    BV_ResetActor(bv_partner, '-150 0 24');
    bv_touch_team = -1;
    bv_touch_actor = bv_last_player = player;
    bv_touches = 1;
    bv_touch_was_block = TRUE;
    player.bv_kind = BV_BLOCK;
    setorigin(bv_ball, '-234 0 66' + '0 24 0' * sign);
    bv_ball.velocity = '0 0 -68';
    BV_PlanBot(bv_partner, -1, TRUE);
    BV_Assert("defender-dives-after-deep-brush", bv_partner.bv_dive_until > time &&
        bv_partner.bv_flying == fly && bv_partner.bv_plan_kind == BV_PASS);
    time = time + 0.46;
    BV_Animate(bv_partner);
    BV_Assert("missed-brush-trails-leg", bv_partner.frame == fly + 1);
    time = time + 0.1;
    BV_Animate(bv_partner);
    BV_Assert("missed-brush-lands-flat", bv_partner.frame == fly + 2 && bv_touches == 1);
};

void(entity player, float step, float sign) BV_CheckWideLandings =
{
    local float clip;
    local vector hit, before;
    BV_BlockTestRally(player);
    frametime = step;
    hit = '30 0 94' + '0 11 0' * sign;
    setorigin(bv_ball, hit);
    bv_ball.velocity = '-440 0 0';
    clip = BV_ANIM_WIDE_LAND_L;
    if (sign < 0) clip = BV_ANIM_WIDE_LAND_R;
    BV_Animate(player);
    BV_Assert("late-block-keeps-lane", player.bv_wide_land == clip && player.origin_y == 0 &&
        BV_FindBlock(hit, hit - '60 0 0'));
    player.flags = player.flags | FL_ONGROUND;
    player.bv_blocking = FALSE;
    time = time + 0.4;
    setorigin(player, '-22 0 24');
    BV_Animate(player);
    BV_Assert("outside-leg-counterbalances", player.frame == clip && player.weaponframe == clip);
    time = time + 0.15;
    BV_Animate(player);
    BV_Assert("wide-plant-then-square", player.frame == clip + 1 && player.origin_y == 0);

    BV_BlockTestRally(player);
    BV_ResetActor(player, '-96 0 44');
    player.flags = player.flags - (player.flags & FL_ONGROUND);
    bv_touch_team = -1; bv_touch_actor = bv_partner; bv_touches = 2;
    BV_BeginPreparation(player, 1);
    player.bv_prepare_started = time - 0.45;
    player.velocity = '28 0 0' + '0 136 0' * sign;
    BV_Animate(player);
    BV_Contact(player, BV_StrikePalm(player));
    BV_Assert("hard-side-drift-commits-fall", player.bv_fall && player.bv_brace_side == sign);
    player.bv_isbot = TRUE;
    time = time + 0.34;
    setorigin(player, '-86 0 24');
    player.flags = player.flags | FL_ONGROUND;
    before = player.origin;
    BV_MoveBot(player);
    time = time + 0.12;
    BV_MoveBot(player);
    clip = BV_ANIM_RISE_L;
    if (sign < 0) clip = BV_ANIM_RISE_R;
    BV_Assert("fall-slides-onto-palm", (player.origin_y - before_y) * sign > 0 && player.frame == clip);
    time = time + 0.11;
    BV_MoveBot(player);
    BV_Assert("attack-fall-rolls-to-forearm", (player.frame == BV_ANIM_SPILL_L && sign > 0) ||
        (player.frame == BV_ANIM_SPILL_R && sign < 0));
    time = time + 0.35;
    BV_MoveBot(player);
    BV_Assert("attack-fall-gathers-before-rise", player.bv_anim_clip == clip && bv_touches == 3);
    player.bv_isbot = FALSE;
};

void(entity player, float step, float sign) BV_CheckChallenge =
{
    local entity rival, attacker, blocker;
    local float elapsed;
    local vector start, finish, exit, center;
    BV_BlockTestRally(player);
    frametime = step;
    rival = bv_opponent2;
    BV_ResetActor(rival, '22 0 44');
    BV_ResetActor(bv_partner, '-140 0 24');
    bv_touch_team = sign; bv_touches = 2;
    if (sign < 0) bv_touch_actor = bv_last_player = bv_partner;
    bv_last_player.bv_kind = BV_SET;
    start = '0 0 96'; finish = '0 0 91';
    setorigin(bv_ball, start);
    bv_ball.velocity = '0 0 -70';
    player.bv_block_started = time - 0.31;
    rival.flags = rival.flags - (rival.flags & FL_ONGROUND);
    rival.bv_takeoff_at = time - 0.14;
    BV_BeginBlock(rival);
    BV_Assert("late-hand-no-counterpress", !BV_TryJoust(start, finish) &&
        !rival.bv_challenge && !player.bv_counterpress);
    rival.bv_block_started = time - 0.31;
    attacker = rival; blocker = player;
    if (sign < 0) { attacker = player; blocker = rival; }
    blocker.velocity_z = 15;
    BV_Animate(attacker); BV_Animate(blocker);
    BV_Assert("one-against-two-at-tape", attacker.frame == BV_ANIM_CHALLENGE &&
        blocker.frame == BV_ANIM_JOUST && attacker.weaponframe == attacker.frame);
    BV_Assert("counterpress-wins-once", BV_TryJoust(start, finish) && blocker.bv_counterpress &&
        attacker.bv_challenge && bv_last_player == blocker && !bv_touches);
    exit = bv_ball.velocity;
    center = bv_ball.origin;
    BV_DrawContact();
    BV_Assert("challenge-shows-shared-ball", bv_display_actor == player &&
        vlen(bv_display_view.origin - BV_ViewContactPoint(0)) < 0.1);
    elapsed = 0;
    while (elapsed < 0.055)
    {
        elapsed = elapsed + step; time = time + step;
        BV_BallStep(step);
    }
    BV_Animate(blocker);
    BV_Assert("elbows-give-with-ball", blocker.frame == BV_ANIM_COUNTERPRESS &&
        bv_ball.origin_x * sign < -1 && bv_ball.origin_z < center_z && bv_ball.velocity == exit);
    while (elapsed < 0.15)
    {
        elapsed = elapsed + step; time = time + step;
        BV_BallStep(step);
    }
    BV_Animate(blocker); BV_Animate(attacker);
    BV_Assert("press-extends-on-exit", blocker.frame == BV_ANIM_COUNTERPRESS + 1 &&
        attacker.frame == BV_ANIM_CHALLENGE + 1 && bv_ball.velocity_x * sign > 30 &&
        bv_ball.origin_x * sign > 0 && !bv_touches && !BV_TryJoust(start, finish));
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
    BV_CheckNetChoices(player, step, sign);
    BV_CheckShortServe(player, step);
    BV_CheckRescueChoices(player, step, sign);
    BV_CheckTapeReplay(player, step, sign);
    BV_CheckCornerReplay(player, step, sign);
    BV_CheckRunningReplay(player, step, sign);
    BV_CheckHighPlatforms(player, step, sign);
    BV_CheckJoust(player, step, sign);
    BV_CheckSecondEffort(player, step, sign);
    BV_CheckQuickCover(player, step, sign);
    BV_CheckReadAndOpen(player, step, sign);
    BV_CheckKneelingSets(player, step, sign);
    BV_CheckBrushChase(player, step, sign);
    BV_CheckWideLandings(player, step, sign);
    BV_CheckChallenge(player, step, sign);
    BV_CheckEndChange(player, step);
};
