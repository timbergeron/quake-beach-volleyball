// SPDX-License-Identifier: GPL-2.0-or-later
// Sample real animation selection, flight, and team decisions in the QC VM.
void(entity player, float style) BV_CheckCarry =
{
    local vector held, previous, reference, launch;
    local float i, worst, delta;
    BV_TestReset(player);
    player.bv_serve_style = style;
    player.bv_assisted = FALSE;
    BV_Animate(player);
    held = bv_ball.origin;
    BV_Assert("server-cradles-ball-in-both-views", player.frame == BV_ANIM_CARRY &&
        player.weaponframe == player.frame && held == player.origin + '17 0 20');
    BV_BeginPreparation(player, 1);
    BV_Animate(player);
    BV_Assert("serve-starts-at-held-ball-without-teleport", bv_ball.origin == held &&
        ((style == BV_FLOAT_SERVE && player.frame == BV_ANIM_FLOAT_LOAD + BV_FLOAT_LOAD_RELEASE) ||
         (style == BV_TOPSPIN_SERVE && player.frame == BV_ANIM_JUMP_SERVE + BV_JUMP_SERVE_RELEASE)));
    // The jump toss ends up over the hitting shoulder.
    reference = player.origin + BV_ReboundPoint(BV_ANIM_FLOAT_SERVE, FALSE);
    if (style == BV_TOPSPIN_SERVE)
        reference = player.origin + BV_ReboundPoint(BV_ANIM_SPIKE, FALSE) + '0 0 1' * BV_JUMP_HEIGHT;
    launch = bv_ball.velocity;
    i = 0;
    worst = 0;
    while ((launch_z > 0 || bv_toss_actor != world) && i < 200)
    {
        previous = bv_ball.origin;
        BV_IntegrateFlight(reference, launch, '0 0 0', BV_STEP, 0, 0);
        if (style == BV_FLOAT_SERVE) bv_step_position_z = reference_z;
        if (style == BV_FLOAT_SERVE) reference = bv_step_position;
        launch = bv_step_velocity;
        BV_BallStep(BV_STEP);
        delta = vlen(bv_ball.origin - previous);
        if (delta > worst) worst = delta;
        i = i + 1;
        if (i == 12)
            BV_Assert("toss-stays-with-palm-through-first-blend",
                fabs(bv_ball.origin_x - held_x - 0.85) < 0.1 &&
                fabs(bv_ball.origin_z - held_z - BV_TossSpeed(player) * 0.1 - 2.2) < 0.3);
    }
    if (style == BV_TOPSPIN_SERVE)
    {
        BV_Assert("topspin-descends-into-striking-palm", bv_live_time >= 1.13 && bv_live_time < 1.16 &&
            bv_ball.velocity_z < -100 && vlen(bv_ball.origin - reference) < 1.2 &&
            worst < 2.5 && bv_toss_actor == world);
        return;
    }
    BV_Assert("toss-smooth-through-release-preserves-apex", worst < 2.5 && i < 200 &&
        bv_toss_actor == world && vlen(reference - bv_ball.origin) < 0.01 &&
        vlen(launch - bv_ball.velocity) < 0.01);
};

void(entity player) BV_CheckBlockFold =
{
    BV_BlockTestRally(player);
    BV_Animate(player);
    BV_Assert("miss-keeps-ordinary-press", player.bv_anim_clip == BV_ANIM_BLOCK_PIKE &&
        !player.bv_fold_clip);
    BV_Assert("swept-left-palm-contact", BV_FindBlock('30 5 94', '-30 5 94'));
    BV_BlockContact(bv_ball.velocity);
    BV_Animate(player);
    BV_Assert("left-contact-folds-left-wrist", player.frame == BV_ANIM_FOLD_C_L + 1 &&
        player.weaponframe == player.frame);
    time = time + 0.22;
    BV_Animate(player);
    BV_Assert("fold-retracts-before-landing", player.frame == BV_ANIM_FOLD_C_L + BV_ANIM_FOLD_C_L_COUNT - 1);
    BV_BlockTestRally(player);
    player.bv_anim_clip = BV_ANIM_BLOCK_L;
    BV_Assert("swept-offset-palm-contact", BV_FindBlock('30 2 94', '-30 2 94'));
    BV_BlockContact(bv_ball.velocity);
    BV_Animate(player);
    BV_Assert("shifted-pair-folds-nearest-wrist", player.bv_anim_clip == BV_ANIM_FOLD_L_R);
    BV_BlockTestRally(player);
    player.bv_block_started = time - 0.48;
    BV_Assert("late-block-reaches-right-palm", BV_FindBlock('30 -5 94', '-30 -5 94'));
    BV_BlockContact(bv_ball.velocity);
    BV_Animate(player);
    BV_Assert("late-block-withdraws-before-tape", player.frame == BV_ANIM_FOLD_C_R + 3);
};

void(entity player) BV_CheckFormation =
{
    bv_serving_team = 1;
    BV_MatchServe();
    BV_UpdateBots();
    BV_Animate(player);
    BV_Assert("two-deep-home-receivers-read-serve", bv_partner.origin_x < -155 &&
        player.origin_x < -155 && bv_partner.origin_y - player.origin_y > 100 &&
        player.bv_anim_clip == BV_ANIM_RECEIVE_READ && bv_partner.bv_anim_clip == BV_ANIM_RECEIVE_READ);
    BV_BeginPreparation(bv_server, 1);
    time = time + BV_ServeTime(bv_server) - 0.08;
    BV_UpdateBots();
    BV_Animate(player);
    BV_Assert("both-receivers-split-before-contact", player.bv_anim_clip == BV_ANIM_SPLIT_STEP &&
        bv_partner.bv_anim_clip == BV_ANIM_SPLIT_STEP);
    bv_serving_team = -1;
    BV_MatchServe();
    BV_UpdateBots();
    BV_Assert("mirrored-bot-receive-pair", bv_opponent1.origin_x > 155 &&
        bv_opponent2.origin_x > 155 && bv_opponent1.bv_anim_clip == BV_ANIM_RECEIVE_READ &&
        bv_opponent2.bv_anim_clip == BV_ANIM_RECEIVE_READ);
    BV_MatchContact(player);
    bv_holder = world;
    bv_ball_state = BV_LIVE;
    setorigin(bv_ball, '180 -55 105');
    bv_ball.velocity = '0 0 -50';
    BV_PlanBot(bv_opponent1, 1, TRUE);
    BV_PlanBot(bv_opponent2, 1, FALSE);
    BV_Assert("only-passer-loads-free-player-moves-to-set", bv_away_receiver == bv_opponent1 &&
        bv_opponent1.bv_preparing && !bv_opponent2.bv_preparing && bv_opponent2.bv_goal_x == 78);
};

void(entity player, float covered) BV_CheckOnTwo =
{
    local entity actor;
    BV_MatchServe();
    actor = bv_opponent1;
    bv_ball_state = BV_LIVE;
    bv_match_phase = BV_MATCH_RALLY;
    bv_holder = world;
    bv_touch_team = 1;
    bv_touches = 1;
    bv_touch_actor = bv_last_player = bv_opponent2;
    bv_touch_actor.bv_kind = BV_PASS;
    setorigin(actor, '58 0 24');
    setorigin(bv_ball, '120 0 119');
    bv_ball.velocity = '0 0 0';
    BV_PlanBot(actor, 1, TRUE);
    BV_Assert("off-net-pass-stays-a-ground-set", !actor.bv_on_two && actor.bv_plan_kind == BV_SET);
    setorigin(bv_ball, '41 0 119');
    if (covered) setorigin(bv_partner, '-22 0 24');
    BV_PlanDefense(-1);
    BV_Assert("defense-waits-for-visible-takeoff", !bv_partner.bv_defense_role);
    BV_PlanBot(actor, 1, TRUE);
    BV_Animate(actor);
    BV_Assert("both-second-ball-choices-show-set-hands", actor.bv_on_two &&
        !(actor.flags & FL_ONGROUND) && actor.bv_anim_clip == BV_ANIM_SET_LOAD &&
        fabs(actor.bv_goal_x - 58) < 1);
    BV_PlanDefense(-1);
    BV_Assert("defense-reads-jump-before-touch-two", bv_partner.bv_defense_role == 1 &&
        player.bv_defense_role == 2 && bv_touches == 1);
    // Only once the feet are up does the hitter close on the ball.
    BV_PlanBot(actor, 1, TRUE);
    if (covered) BV_Assert("covered-lane-stays-under-the-set", fabs(actor.bv_goal_x - 58) < 1);
    else BV_Assert("open-lane-drifts-under-the-ball", actor.bv_goal_x > 43 && actor.bv_goal_x < 48);
    time = time + 0.24;
    setorigin(actor, actor.bv_goal + '0 0 20');
    setorigin(bv_ball, '41 0 98');
    bv_ball.velocity = '0 0 -115';
    BV_Animate(actor);
    if (covered)
        BV_Assert("covered-lane-shows-jump-set", actor.bv_anim_clip == BV_ANIM_SET_TOUCH);
    else
        BV_Assert("open-lane-draws-hitting-arm", actor.bv_anim_clip == BV_ANIM_ATTACK_SWING ||
            actor.bv_anim_clip == BV_ANIM_ATTACK_LOAD);
    BV_Assert("second-ball-uses-live-reach", BV_TryContacts(bv_ball.origin, bv_ball.origin - '0 0 1'));
    if (covered)
        BV_Assert("covered-lane-jump-sets-to-partner", actor.bv_kind == BV_SET &&
            actor.bv_pass_lane == BV_LANE_JUMP && bv_touches == 2);
    else
        BV_Assert("open-lane-attacks-on-two", (actor.bv_kind == BV_SPIKE || actor.bv_kind == BV_ROLL) &&
            bv_ball.velocity_x < 0 && bv_touches == 2);
};

void(entity player) BV_CheckPursuit =
{
    BV_MatchServe();
    bv_ball_state = BV_LIVE;
    bv_match_phase = BV_MATCH_RALLY;
    bv_holder = world;
    bv_touch_team = -1;
    bv_touches = 1;
    bv_touch_actor = player;
    setorigin(bv_partner, '-50 102 24');
    setorigin(bv_ball, '-46 154 108');
    bv_ball.velocity = '0 0 -30';
    BV_PlanBot(bv_partner, -1, TRUE);
    BV_Assert("playable-shank-turns-runner-past-line", bv_partner.bv_goal_y > BV_HALF_WIDTH &&
        bv_partner.bv_goal_x <= -28 && bv_partner.bv_plan_kind == BV_PASS &&
        bv_partner.v_angle_y > 65 && bv_partner.v_angle_y < 115);
    setorigin(bv_ball, '-50 189 65');
    bv_ball.velocity = '0 0 -85';
    BV_PlanBot(bv_partner, -1, TRUE);
    BV_Assert("emergency-dive-can-save-own-shank-outside-line",
        bv_partner.bv_dive_until > time && bv_partner.bv_goal_y > 128);
    BV_ResetActor(bv_partner, '-200 -85 24');
    setorigin(bv_ball, '-46 154 108');
    bv_ball.velocity = '0 0 -30';
    BV_PlanBot(bv_partner, -1, TRUE);
    BV_Assert("no-hopeless-chase", bv_home_receiver == world && !bv_partner.bv_preparing &&
        fabs(bv_partner.bv_goal_y) <= 112);
    setorigin(bv_partner, '-50 102 24');
    bv_touch_team = 1;
    bv_touch_actor = bv_opponent1;
    BV_PlanBot(bv_partner, -1, TRUE);
    BV_Assert("leave-untouched-out-ball", bv_home_receiver == world && !bv_partner.bv_preparing);
    setorigin(bv_opponent2, '42 -106 24');
    setorigin(bv_ball, '30 -159 108');
    BV_PlanBot(bv_opponent1, 1, TRUE);
    BV_PlanBot(bv_opponent2, 1, FALSE);
    BV_Assert("mirror-save-clears-post-and-partner-follows", bv_opponent2.bv_goal_y < -128 &&
        bv_opponent2.bv_goal_x >= 28 && bv_opponent1.bv_goal_y == -108);
};

void(entity player) BV_CheckReactions =
{
    local vector position, view;
    BV_MatchServe();
    setorigin(bv_opponent1, '78 -20 24');
    setorigin(bv_opponent2, '78 19 24');
    position = player.origin;
    view = player.v_angle;
    player.fixangle = FALSE;
    bv_opponent1.flags = bv_opponent1.flags - (bv_opponent1.flags & FL_ONGROUND);
    BV_MatchPoint(1, "BALL DOWN");
    time = time + 0.3;
    BV_UpdateBots();
    BV_Assert("airborne-player-finishes-jump-before-slap", !bv_slap_at &&
        bv_opponent1.bv_anim_clip == BV_ANIM_TAKEOFF);
    bv_opponent1.flags = bv_opponent1.flags | FL_ONGROUND;
    BV_UpdateBots();
    BV_Assert("landing-before-reaction", bv_opponent1.bv_anim_clip == BV_ANIM_LAND);
    time = time + 0.35;
    BV_UpdateBots();
    time = time + 0.27;
    BV_UpdateBots();
    BV_Assert("winners-turn-and-meet-palms", bv_opponent1.bv_anim_clip == BV_ANIM_SLAP_UP &&
        bv_opponent2.bv_anim_clip == BV_ANIM_SLAP_DOWN && bv_opponent1.angles_y == 90 &&
        bv_opponent2.angles_y == 270 && bv_opponent1.frame - BV_ANIM_SLAP_UP ==
        bv_opponent2.frame - BV_ANIM_SLAP_DOWN);
    BV_Assert("losing-partner-nods-human-keeps-control", bv_partner.bv_anim_clip == BV_ANIM_ACK &&
        player.origin == position && player.v_angle == view && !player.fixangle);
    BV_MatchServe();
    BV_UpdateBots();
    BV_Assert("next-serve-clears-gestures", !bv_slap_at && bv_opponent2.bv_anim_clip == BV_ANIM_CARRY &&
        bv_partner.bv_anim_clip == BV_ANIM_RECEIVE_READ);
    BV_MatchPoint(1, "BALL DOWN");
    time = time + 1;
    BV_UpdateBots();
    BV_Assert("distant-winners-pump-without-warping", !bv_slap_at &&
        bv_opponent1.bv_anim_clip == BV_ANIM_PUMP && bv_opponent2.bv_anim_clip == BV_ANIM_PUMP);
};

void(entity player) BV_RunParityTests =
{
    local float saved, step;
    saved = time;
    step = frametime;
    BV_StopMatch();
    BV_TestReset(player);
    frametime = 0.02;
    BV_AnimateFootwork(player, '0 120 0');
    BV_Assert("shuffle-uses-exported-stride", fabs(player.bv_anim_phase - 120 * 0.02 / BV_STRIDE_SHUFFLE_L) < 0.001);
    BV_AnimateFootwork(player, '120 0 0');
    BV_Assert("run-keeps-phase-at-direction-change", fabs(player.bv_anim_phase - 120 * 0.02 / BV_STRIDE_SHUFFLE_L -
        120 * 0.02 / BV_STRIDE_RUN) < 0.001);
    frametime = step;
    BV_CheckCarry(player, BV_FLOAT_SERVE);
    BV_CheckCarry(player, BV_TOPSPIN_SERVE);
    BV_StartMatch(player);
    BV_CheckBlockFold(player);
    BV_CheckFormation(player);
    BV_CheckOnTwo(player, FALSE);
    BV_CheckOnTwo(player, TRUE);
    BV_CheckPursuit(player);
    BV_CheckReactions(player);
    BV_StopMatch();
    time = saved;
};
