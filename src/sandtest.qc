// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* Marks in the sand: one for each step, a bounded number, and none after raking. */
void(entity player, float distance) BV_SandTestRun =
{
    local float step;
    step = 0;
    player.velocity = '120 0 0';
    while (step < distance)
    {
        time = time + frametime;
        setorigin(player, player.origin + '1 0 0' * 120 * frametime);
        BV_AnimateFootwork(player, player.velocity);
        BV_TreadSand(player);
        step = step + 120 * frametime;
    }
    player.velocity = '0 0 0';
};

void(entity player) BV_RunSandTests =
{
    local entity mark;
    local vector place;
    local float saved_time, saved_frametime, saved_marks, count, left, right, i;
    saved_time = time;
    saved_frametime = frametime;
    saved_marks = autocvar_bv_sand_marks;
    frametime = 0.02;
    autocvar_bv_sand_marks = 480;
    BV_TestReset(player);
    BV_RakeSand();
    BV_Assert("raked-sand-has-no-marks", !bv_print_count && bv_print_first == world && bv_print_last == world);

    BV_ResetAnimation(player);
    setorigin(player, '-200 20 24');
    player.v_angle = '0 0 0';
    player.bv_tread_at = player.origin;
    player.bv_tread_phase = player.bv_anim_phase;
    player.bv_tread_air = FALSE;
    // Five full strides at one pace: ten feet, left and right in turn.
    BV_SandTestRun(player, 5 * BV_STRIDE_RUN);
    left = right = 0;
    mark = bv_print_first;
    while (mark != world)
    {
        if (mark.frame == BV_PRINT_LEFT) left = left + 1;
        if (mark.frame == BV_PRINT_RIGHT) right = right + 1;
        if (mark.frame == BV_PRINT_LEFT && mark.origin_y < 20) left = -100;
        if (mark.frame == BV_PRINT_RIGHT && mark.origin_y > 20) right = -100;
        mark = mark.bv_print_next;
    }
    BV_Assert("each-stride-leaves-both-feet", fabs(left - 5) <= 1 && fabs(right - 5) <= 1);
    BV_Assert("strides-leave-nothing-else", left + right == bv_print_count);

    count = bv_print_count;
    BV_TreadSand(player);
    BV_TreadSand(player);
    BV_Assert("standing-still-adds-no-steps", bv_print_count == count);
    setorigin(player, '-288 0 24');
    BV_TreadSand(player);
    BV_Assert("return-to-serve-leaves-no-trail", bv_print_count == count);

    player.flags = player.flags - (player.flags & FL_ONGROUND);
    BV_TreadSand(player);
    BV_Assert("jump-plants-both-feet", bv_print_count == count + 2);
    time = time + 0.5;
    player.flags = player.flags | FL_ONGROUND;
    BV_TreadSand(player);
    BV_Assert("landing-digs-in", bv_print_count == count + 3 && bv_print_last.frame >= BV_PRINT_LANDING &&
        bv_print_last.frame < BV_PRINT_LANDING + BV_PRINT_LANDINGS);

    BV_RakeSand();
    BV_MarkSand('-100 0 0', BV_PRINT_LEFT);
    BV_MarkSand('100 0 0', BV_PRINT_LEFT);
    BV_MarkSand('140 0 0', BV_PRINT_LEFT);
    BV_RakeTo(0);
    BV_Assert("rake-smooths-only-behind-it", bv_print_count == 2 && bv_print_first.origin_x == 100);
    BV_RakeTo(120);
    BV_Assert("rake-keeps-the-list-whole", bv_print_count == 1 && bv_print_first == bv_print_last &&
        bv_print_last.origin_x == 140);

    BV_RakeSand();
    i = 0;
    while (i < 12)
    {
        BV_MarkSand('60 10 0', BV_PRINT_RIGHT);
        i = i + 1;
    }
    BV_Assert("trodden-spot-churns-without-piling-up", bv_print_count == 2 && bv_print_last.frame >= BV_PRINT_SCUFF &&
        bv_print_last.frame < BV_PRINT_SCUFF + BV_PRINT_SCUFFS);

    BV_RakeSand();
    autocvar_bv_sand_marks = 40;
    i = 0;
    while (i < 60)
    {
        place = '-300 0 0';
        place_x = place_x + i * 10;
        BV_MarkSand(place, BV_PRINT_LEFT);
        i = i + 1;
    }
    BV_Assert("oldest-marks-make-room", bv_print_count == 40 && bv_print_first.origin_x == -100);
    BV_Assert("old-marks-fade-first", bv_print_first.alpha > 0 && bv_print_first.alpha < 0.1 &&
        bv_print_last.alpha == BV_PRINT_ALPHA);
    autocvar_bv_sand_marks = 0;
    BV_MarkSand('0 0 0', BV_PRINT_LEFT);
    BV_Assert("marks-can-be-turned-off", bv_print_last.origin_x != 0);
    autocvar_bv_sand_marks = 480;
    BV_RakeSand();
    BV_MarkSand('0 300 0', BV_PRINT_LEFT);
    BV_Assert("marks-stay-around-the-court", !bv_print_count);

    // Every mark lies just over the uneven sand that is drawn there.
    BV_MarkSand('-130 45 0', BV_PRINT_BALL);
    BV_Assert("marks-lie-on-the-drawn-sand", !bv_print_last.solid &&
        fabs(bv_print_last.origin_z - BV_SandHeight('-130 45 0') - 0.2) < 0.001 && bv_print_last.origin_z < BV_SAND_TOP + 0.2);
    BV_Assert("prints-face-the-stride", BV_PrintFacing(BV_PRINT_LEFT, BV_PRINT_HEADINGS, 90) == BV_PRINT_LEFT + 4 &&
        BV_PrintFacing(BV_PRINT_RIGHT, BV_PRINT_HEADINGS, -90) == BV_PRINT_RIGHT + 12 &&
        BV_PrintFacing(BV_PRINT_DIVE, BV_PRINT_DIVES, 720) == BV_PRINT_DIVE);

    BV_StartMatch(player);
    BV_Assert("new-match-starts-on-raked-sand", !bv_print_count && !bv_rake_at);
    BV_MarkSand('-90 0 0', BV_PRINT_LEFT);
    BV_MarkSand('90 0 0', BV_PRINT_LEFT);
    bv_match_goal = 3;
    bv_away_score = 2;
    bv_match_phase = BV_MATCH_RALLY;
    BV_MatchPoint(1, "BALL DOWN");
    BV_Assert("sand-stays-worn-until-the-rake", bv_match_phase == BV_MATCH_OVER && bv_print_count == 2);
    time = bv_rake_at + BV_RAKE_END / BV_RAKE_SPEED;
    BV_UpdateSand();
    BV_Assert("rake-crosses-the-court", bv_print_count == 1 && bv_print_first.origin_x == 90);
    // Leaving for practice does not stop it halfway.
    BV_StopMatch();
    time = time + BV_RAKE_END / BV_RAKE_SPEED + 0.1;
    BV_UpdateSand();
    BV_Assert("rake-finishes-the-court", !bv_print_count && !bv_rake_at);

    BV_RakeSand();
    time = saved_time;
    frametime = saved_frametime;
    autocvar_bv_sand_marks = saved_marks;
};
