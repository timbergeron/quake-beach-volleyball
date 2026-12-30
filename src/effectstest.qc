// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* The engine must know the sand effect, and starting it must leave the game alone. */
void() BV_RunEffectsTests =
{
    local vector place, pace;
    local float state;
    BV_Assert("engine-has-scripted-particles", bv_fx_ready);
    BV_Assert("sand-effect-is-registered", bv_fx_sand > 0);
    place = bv_ball.origin;
    pace = bv_ball.velocity;
    state = bv_ball_state;
    BV_KickSand('100 20 3.4', '300 0 -400', 100);
    BV_KickSand('0 500 0', '0 0 0', 0);
    BV_FootSpray('0 0 0', '150 0 0', FALSE);
    BV_FootSpray('0 0 0', '150 0 90', TRUE);
    BV_Assert("effects-leave-the-ball-alone", bv_ball.origin == place && bv_ball.velocity == pace &&
        bv_ball_state == state);
};
