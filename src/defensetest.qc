// SPDX-License-Identifier: GPL-2.0-or-later
// Exercise the live planner, contact and recovery clocks on the same ball.
void(float pose) BV_ReportReach =
{
    BV_ReportRebound(pose, FALSE);
    BV_ReportRebound(pose, TRUE);
};

void(entity player, float touches, float sign, float step) BV_CheckRunout =
{
    local entity runner;
    local vector before, across;
    local float i, pose, speed, plan;
    bv_serving_team = -1;
    BV_MatchServe();
    bv_accumulator = 0;
    bv_ball_state = BV_LIVE;
    bv_match_phase = BV_MATCH_RALLY;
    bv_holder = world;
    bv_touch_team = -1;
    bv_touches = touches;
    bv_touch_actor = bv_last_player = player;
    runner = bv_partner;
    across = '0 1 0' * sign;
    BV_ResetActor(runner, '-104 0 24' + across * 90);
    setorigin(bv_ball, '-104 0 98' + across * 178);
    bv_ball.velocity = '0 0 -30';
    frametime = step;
    plan = i = 0;
    while (i < 0.8 && bv_last_player == player && bv_ball_state == BV_LIVE)
    {
        if (i + 0.0001 >= plan)
        {
            BV_PlanBot(runner, -1, TRUE);
            plan = plan + 0.08;
        }
        BV_MoveBot(runner);
        BV_UpdateBall();
        time = time + step;
        i = i + step;
    }
    pose = BV_ANIM_SAVE_R;
    if (sign < 0) pose = BV_ANIM_SAVE_L;
    if (touches == 2)
    {
        pose = BV_ANIM_RUNOUT_L;
        if (sign < 0) pose = BV_ANIM_RUNOUT_R;
    }
    BV_Assert("runner-reaches-shank-in-stride", bv_last_player == runner &&
        runner.origin * across > 128 && runner.velocity * across > 35 &&
        runner.bv_kind == BV_PASS && bv_touches == touches + 1 && bv_display_frame == pose);
    BV_Animate(runner);
    if (touches == 1)
        BV_Assert("one-arm-second-touch-to-mate", runner.frame == pose && runner.weaponframe == pose &&
            bv_ball.velocity * across < 0 && bv_ball.velocity_z > 0);
    else
    {
        BV_PredictFlight(bv_ball.origin, bv_ball.velocity, bv_ball_spin, bv_ball_float, bv_ball_phase);
        BV_Assert("angled-third-touch-high-infield", runner.frame == pose && runner.weaponframe == pose &&
            bv_ball.velocity * across < 0 && bv_ball.velocity_x > 0 && bv_ball.velocity_z > 170 &&
            bv_landing_x > 0 && BV_InCourt(bv_landing));
    }
    before = runner.origin;
    speed = runner.velocity * across;
    runner.bv_goal = before - across * 90;
    i = 0;
    while (i < 0.14)
    {
        BV_MoveBot(runner);
        time = time + step;
        i = i + step;
    }
    BV_Assert("outside-foot-brakes-before-turn", (runner.origin - before) * across > 4 &&
        runner.velocity * across > 0 && runner.velocity * across < speed);
    if (touches == 2)
    {
        while (i + 0.0001 < 0.28)
        {
            BV_MoveBot(runner);
            time = time + step;
            i = i + step;
        }
        BV_Assert("third-touch-overhead-in-stride", runner.frame == pose + 2 &&
            runner.weaponframe == runner.frame && runner.velocity * across > 0 &&
            (runner.origin - before) * across > 9);
    }
    time = time + 0.2;
    BV_MoveBot(runner);
    BV_Assert("runout-releases-steering", runner.velocity * across < speed);
};

void(entity player) BV_CheckLowDefense =
{
    local entity a, b;
    local vector entry, view;
    BV_BlockTestRally(player);
    BV_Assert("high-center-gap-beats-fingers", !BV_FindBlock('30 0 97', '-30 0 97'));
    BV_Assert("outside-edge-clears-hand", !BV_FindBlock('30 12 97', '-30 12 97'));
    BV_Assert("high-brush-turns-up-and-out", BV_FindBlock('30 8 97', '-30 8 97') &&
        bv_block_surface_z > player.bv_block_normal_z && bv_block_surface_y > 0);
    BV_BlockContact('-500 0 0');
    BV_Assert("brush-folds-contacted-hand-without-power", player.bv_fold_clip == BV_ANIM_FOLD_C_L &&
        bv_ball.velocity_z > 0 && bv_ball.velocity_y > 0 && vlen(bv_ball.velocity) < 500);
    BV_BlockTestRally(player);
    BV_Assert("mirror-fingertip-deflection", BV_FindBlock('30 -8 97', '-30 -8 97') &&
        bv_block_surface_y < 0 && bv_block_hand < 0);
    player.bv_anim_clip = BV_ANIM_BLOCK_R;
    BV_Assert("shifted-press-opens-opposite-edge", !BV_FindBlock('30 8 94', '-30 8 94') &&
        BV_FindBlock('30 -14 94', '-30 -14 94'));
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-125 0 24');
    BV_BeginPreparation(player, 1);
    player.bv_prepare_started = time - 0.4;
    entry = player.origin + '22 0 12';
    setorigin(bv_ball, entry);
    bv_ball.velocity = '-440 0 -60';
    BV_Contact(player, entry);
    BV_Animate(player);
    BV_Assert("drive-sinks-into-low-dig", player.frame == BV_ANIM_DIG && bv_display_frame == player.frame);
    time = time + 0.14;
    BV_Animate(player);
    BV_Assert("dig-parts-early", player.frame == BV_ANIM_DIG + 1 && player.weaponframe == player.frame);
    time = time + 0.12;
    BV_Animate(player);
    BV_Assert("manageable-drive-skips-seat", player.frame == BV_ANIM_DIG + 4 && player.bv_recoil < 0.25);
    BV_BlockTestRally(player);
    BV_ResetActor(player, '-125 0 24');
    BV_BeginPreparation(player, 1);
    setorigin(bv_ball, entry);
    bv_ball.velocity = '-185 0 -60';
    BV_Contact(player, entry);
    BV_Assert("soft-ball-keeps-pass-lift", !player.bv_rescue_frame && bv_display_frame != BV_ANIM_DIG);

    bv_serving_team = -1;
    BV_MatchServe();
    BV_MatchContact(player);
    bv_serve_pending = FALSE;
    bv_holder = world;
    bv_ball_state = BV_LIVE;
    a = bv_opponent1;
    b = bv_opponent2;
    setorigin(a, '170 -25 24');
    setorigin(b, '170 25 24');
    setorigin(bv_ball, '118 0 68');
    bv_ball.velocity = '240 0 -90';
    bv_intercept = '170 0 44';
    bv_intercept_time = 0.23;
    BV_PlanBot(a, 1, FALSE);
    BV_PlanBot(b, 1, FALSE);
    if (bv_seam_owner == b) { a = bv_opponent2; b = bv_opponent1; }
    time = time + 0.14;
    setorigin(bv_ball, '151 0 52');
    BV_Animate(a);
    BV_Animate(b);
    BV_Assert("late-seam-check-has-one-owner", a.bv_preparing && !b.bv_preparing &&
        a.bv_pass_lane == BV_LANE_LOW &&
        !b.bv_armed_until && b.bv_anim_clip == BV_ANIM_YIELD && bv_seam_owner == a);
    time = time + 0.14;
    BV_Animate(b);
    BV_Assert("seam-loser-withdraws", b.frame > BV_ANIM_YIELD && !b.bv_preparing);
    BV_Contact(a, a.origin + BV_Heading(a.v_angle_y) * 18 + '0 0 10');
    BV_Assert("only-caller-digs-the-seam", bv_touches == 1 && bv_last_player == a &&
        bv_display_frame == a.bv_seam_frame && !b.bv_contact_latched);
    BV_Animate(a);
    BV_Assert("seam-reaches-on-inside-knee", a.frame == bv_display_frame &&
        ((a.origin_y < 0 && a.frame == BV_ANIM_SEAM_R) || (a.origin_y > 0 && a.frame == BV_ANIM_SEAM_L)));
    time = time + 0.11;
    BV_Animate(a);
    BV_Assert("seam-lifts-before-recovery", a.frame == a.bv_seam_frame + 1 && a.weaponframe == a.frame);

    BV_MatchServe();
    BV_UpdateBots();
    BV_Assert("partner-signals-behind-back", bv_partner.bv_anim_clip == BV_ANIM_SIGNAL &&
        bv_server == player && !bv_partner.bv_preparing);
    time = time + 0.35;
    BV_UpdateBall();
    BV_Animate(player);
    entry = bv_ball.origin;
    view = bv_ball.angles;
    BV_Assert("turn-grip-keeps-ball-seated", player.frame == BV_ANIM_CARRY + 1 &&
        player.weaponframe == player.frame && entry == BV_CarryPoint(player) &&
        vlen(view) > 1 && bv_ball_spin == '0 0 0');
    BV_BeginPreparation(player, 1);
    BV_UpdateBots();
    BV_Assert("signal-through-toss-preserves-panels", bv_partner.bv_anim_clip == BV_ANIM_SIGNAL &&
        bv_ball.angles == view && bv_ball.origin == entry);
    BV_MatchContact(player);
    BV_Animate(bv_partner);
    BV_Assert("signal-held-through-strike", bv_partner.bv_anim_clip == BV_ANIM_SIGNAL);
    time = time + 0.20;
    BV_Animate(bv_partner);
    BV_Assert("serve-releases-signal", bv_partner.bv_anim_clip != BV_ANIM_SIGNAL);
    setorigin(a, '160 -20 24');
    setorigin(b, '160 44 24');
    a.bv_low_until = time + 0.4;
    view = player.v_angle;
    BV_MatchPoint(-1, "BALL DOWN");
    time = time + 0.51;
    frametime = 0.02;
    while (time < bv_match_next - 0.8)
    {
        BV_UpdateBots();
        time = time + frametime;
    }
    BV_Assert("helper-steps-to-palm-distance", fabs(vlen(a.origin - b.origin) - 39) < 1.1 &&
        a.origin_y == -20 && b.origin_y < 21);
    BV_Assert("low-partner-tap-synchronized", a.frame == BV_ANIM_KNEEL + 1 &&
        b.frame == BV_ANIM_ASSIST + 1 && player.v_angle == view);
    BV_MatchServe();
    BV_UpdateBots();
    BV_Assert("serve-interrupts-low-tap", bv_check_on == world && !a.bv_low_until &&
        a.bv_anim_clip != BV_ANIM_KNEEL && b.bv_anim_clip != BV_ANIM_ASSIST);
};

void(entity player, float side, float step) BV_CheckDiveReach =
{
    local vector entry, outside, direction;
    local float pose;
    frametime = step;
    BV_PassTestBall(player, '0 0 0', '0 0 -150');
    player.angles_y = player.v_angle_y = 0;
    direction = '1 0 0';
    if (side) direction = '0 1 0' * side;
    BV_SetDiveDirection(player, direction);
    player.bv_dive_until = time + 0.48;
    pose = BV_DiveFrame(player);
    BV_ContactZone(player, player.origin);
    entry = bv_hand_position + '0 0 1' * bv_hand_radius;
    outside = bv_hand_position + direction * (bv_hand_radius + 0.1);
    BV_Release(player);
    BV_Assert("launch-cannot-dig", !BV_TryContacts(entry, entry - '0 0 2'));
    time = time + step * floor(0.26 / step);
    player.bv_armed_until = time + 0.06;
    BV_Animate(player);
    BV_Assert("dive-misses-outside-forearms", !BV_TryContacts(outside + '0 0 4', outside - '0 0 4'));
    setorigin(bv_ball, entry);
    BV_Assert("dive-sweep-uses-extended-pose", player.frame == pose && player.weaponframe == pose &&
        BV_TryContacts(entry + '0 0 1', entry - '0 0 3') && vlen(bv_ball.origin - entry) < 0.01);
    time = time + 0.03;
    BV_DrawContact();
    BV_Assert("dive-rebounds-once-in-both-views", bv_display_frame == pose &&
        bv_display_world.origin == bv_ball.origin && vlen(bv_display_view.origin - BV_ViewContactPoint(0)) < 0.01 &&
        bv_ball.velocity_z > 0 && !BV_TryContacts(entry, entry - '0 0 1'));
};

void(entity player) BV_RunDefenseTests =
{
    local float saved, step, accumulator;
    accumulator = bv_accumulator;
    saved = time;
    step = frametime;
    BV_ReportReach(BV_ANIM_DIVE + 8);
    BV_ReportReach(BV_ANIM_PANCAKE + 2);
    BV_ReportReach(BV_ANIM_OVERHEAD_DIG + 2);
    BV_ReportReach(BV_ANIM_HOP_SERVE + BV_ANIM_HOP_SERVE_COUNT - 1);
    BV_ReportReach(BV_ANIM_SLIDE_L + 6);
    BV_ReportReach(BV_ANIM_SLIDE_R + 6);
    BV_ReportReach(BV_ANIM_DIG);
    BV_ReportReach(BV_ANIM_CHEST_BUMP);
    BV_ReportReach(BV_ANIM_TWIST_L);
    BV_ReportReach(BV_ANIM_TWIST_R);
    BV_ReportReach(BV_ANIM_JOUST);
    BV_ReportReach(BV_ANIM_CHALLENGE);
    BV_ReportReach(BV_ANIM_FLY_L);
    BV_ReportReach(BV_ANIM_FLY_R);
    BV_ReportReach(BV_ANIM_DOUBLE_KNEE);
    BV_ReportReach(BV_ANIM_SAVE_L);
    BV_ReportReach(BV_ANIM_SAVE_R);
    BV_ReportReach(BV_ANIM_RUNOUT_L);
    BV_ReportReach(BV_ANIM_RUNOUT_R);
    BV_CheckDiveReach(player, 0, 0.02);
    BV_CheckDiveReach(player, 0, 0.01);
    BV_CheckDiveReach(player, 1, 0.02);
    BV_CheckDiveReach(player, -1, 0.01);
    BV_TestReset(player);
    BV_StartMatch(player);
    BV_CheckLowDefense(player);
    BV_CheckRunout(player, 1, 1, 0.02);
    BV_CheckRunout(player, 1, -1, 0.01);
    BV_CheckRunout(player, 2, 1, 0.01);
    BV_CheckRunout(player, 2, -1, 0.02);
    BV_StopMatch();
    time = saved;
    frametime = step;
    bv_accumulator = accumulator;
    BV_TestReset(player);
};
