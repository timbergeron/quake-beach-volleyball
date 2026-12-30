// SPDX-License-Identifier: GPL-2.0-or-later
/* Optional renderer fixture, enabled only with bv_handview. It freezes exact
 * exported hand poses in the playing camera; gameplay tests cover selection.
 */
.float bv_handview_capture;

void(entity player) BV_HandVisualSetup =
{
    player.movetype = MOVETYPE_NONE;
    player.solid = SOLID_NOT;
    player.velocity = '0 0 0';
    player.bv_assisted = FALSE;
    player.bv_overlays = FALSE;
    bv_holder = world;
    bv_ball_state = BV_IDLE;
    if (cvar("bv_handview") != 32 && cvar("bv_handview") != 53 &&
        (cvar("bv_handview") < 68 || cvar("bv_handview") > 71) &&
        (cvar("bv_handview") < 60 || cvar("bv_handview") > 63) &&
        (cvar("bv_handview") < 40 || cvar("bv_handview") > 45)) bv_ball.modelindex = 0;
    setorigin(player, '-285 0 24');
    player.v_angle = '0 0 0';
    player.angles = player.v_angle;
    player.fixangle = TRUE;
    if (cvar("bv_handview") == 32) setorigin(bv_ball, BV_CarryPoint(player));
};

void() BV_HandVisualObserve =
{
    local float view, frame;
    view = cvar("bv_handview");
    frame = BV_ANIM_READY;
    if (view == 2) frame = BV_ANIM_SET_TOUCH + BV_ANIM_SET_TOUCH_COUNT - 1;
    if (view == 3) frame = BV_ANIM_SET + 3;
    if (view == 4) frame = BV_AnimationFrame(BV_ANIM_FLOAT_LOAD, BV_ANIM_FLOAT_LOAD_COUNT, 0.5, FALSE);
    if (view == 5) frame = BV_AnimationFrame(BV_ANIM_FLOAT_SERVE, BV_ANIM_FLOAT_SERVE_COUNT, 0.2, FALSE);
    if (view == 6) frame = BV_AnimationFrame(BV_ANIM_CUT, BV_ANIM_CUT_COUNT, 0.25, FALSE);
    if (view == 7) frame = BV_AnimationFrame(BV_ANIM_CUT_AWAY, BV_ANIM_CUT_AWAY_COUNT, 0.25, FALSE);
    if (view == 8) frame = BV_ANIM_PASS_LOAD + BV_ANIM_PASS_LOAD_COUNT - 1;
    if (view == 9) frame = BV_ANIM_PASS;
    if (view == 10) frame = BV_ANIM_PASS_L + 3;
    if (view == 11) frame = BV_ANIM_PASS_R + 3;
    if (view == 12) frame = BV_ANIM_APPROACH + BV_ANIM_APPROACH_COUNT - 1;
    if (view == 13) frame = BV_ANIM_ATTACK_LOAD;
    if (view == 14) frame = BV_AnimationFrame(BV_ANIM_ATTACK_SWING, BV_ANIM_ATTACK_SWING_COUNT, 0.9, FALSE);
    if (view == 15) frame = BV_ANIM_SPIKE;
    if (view == 16) frame = BV_AnimationFrame(BV_ANIM_SPIKE, BV_ANIM_SPIKE_COUNT, 0.34, FALSE);
    if (view == 17) frame = BV_AnimationFrame(BV_ANIM_SPIKE, BV_ANIM_SPIKE_COUNT, 0.17, FALSE);
    if (view == 18) frame = BV_ANIM_BLOCK_LOAD + BV_ANIM_BLOCK_LOAD_COUNT - 1;
    if (view == 19) frame = BV_ANIM_BLOCK_PIKE + 7;
    if (view == 20) frame = BV_ANIM_BLOCK_L + 7;
    if (view == 21) frame = BV_ANIM_BLOCK_R + 7;
    if (view == 22) frame = BV_ANIM_JUMP_SERVE + BV_JUMP_SERVE_RELEASE;
    if (view == 23) frame = BV_ANIM_SET_TOUCH;
    if (view == 24) frame = BV_ANIM_BACK_SET + 3;
    if (view == 25) frame = BV_ANIM_SET_SPLIT + 3;
    if (view == 26) frame = BV_ANIM_JUMP_SET + 3;
    if (view == 27) frame = BV_AnimationFrame(BV_ANIM_RUN, BV_ANIM_RUN_COUNT, 0.27, TRUE);
    if (view == 28) frame = BV_ANIM_SET_LOAD + 4;
    if (view == 29) frame = BV_ANIM_SET_LOAD + 7;
    if (view == 30) frame = BV_ANIM_SET + 16;
    if (view == 31) frame = BV_ANIM_PASS_LOAD + 3;
    if (view == 32) frame = BV_ANIM_CARRY;
    if (view == 33) frame = BV_ANIM_RECEIVE_READ;
    if (view == 34) frame = BV_ANIM_SPLIT_STEP + 4;
    if (view == 35) frame = BV_ANIM_FOLD_C_L + 2;
    if (view == 36) frame = BV_ANIM_FOLD_C_R + 2;
    if (view == 37) frame = BV_ANIM_SLIDE_L + 6;
    if (view == 38) frame = BV_ANIM_SLIDE_R + 6;
    if (view == 39) frame = BV_ANIM_SLIDE_L + 12;
    if (view == 46) frame = BV_ANIM_JUMP_BACK_L + 2;
    if (view == 47) frame = BV_ANIM_SOLO_L + 3;
    if (view == 48) frame = BV_ANIM_SOLO_R + 3;
    if (view == 49) frame = BV_ANIM_ROLL + 2;
    if (view == 50) frame = BV_ANIM_PANCAKE + 2;
    if (view == 51) frame = BV_ANIM_OVERHEAD_DIG + 2;
    if (view == 52) frame = BV_ANIM_HOP_SERVE + BV_ANIM_HOP_SERVE_COUNT - 1;
    if (view == 54) frame = BV_ANIM_REDIRECT + 3;
    if (view == 55) frame = BV_ANIM_HOP_SERVE;
    if (view == 56) frame = BV_ANIM_SKID + 1;
    if (view == 57) frame = BV_ANIM_STEP_SET + 2;
    if (view == 58) frame = BV_ANIM_RUNNING_BUMP + 1;
    if (view == 59) frame = BV_ANIM_RISE_L;
    if (view == 64) frame = BV_ANIM_SPILL_L;
    if (view == 65) frame = BV_ANIM_SPILL_R;
    if (view == 66) frame = BV_ANIM_APPROACH + 14;
    if (view == 67) frame = BV_ANIM_JOUST + 1;
    if ((view >= 40 && view <= 45) || view == 53 || (view >= 60 && view <= 63) ||
        (view >= 68 && view <= 71))
    {
        frame = BV_ANIM_SET;
        self.bv_pass_lane = BV_LANE_FRONT;
        if (view == 41) { frame = BV_ANIM_SET_SPLIT; self.bv_pass_lane = BV_LANE_LOW; }
        self.bv_kind = BV_SET;
        if (view == 42) { frame = BV_ANIM_PASS; self.bv_kind = BV_PASS; }
        if (view == 43) { frame = BV_ANIM_FLOAT_SERVE; self.bv_kind = BV_SERVE; }
        if (view == 44) { frame = BV_ANIM_SPIKE; self.bv_kind = BV_SPIKE; }
        if (view == 45) { frame = BV_ANIM_ROLL; self.bv_kind = BV_ROLL; }
        if (view == 53) { frame = BV_ANIM_REDIRECT + 2; self.bv_kind = BV_BLOCK; }
        if (view == 60) { frame = BV_ANIM_CHEST_BUMP; self.bv_kind = BV_PASS; }
        if (view == 61) { frame = BV_ANIM_TWIST_L; self.bv_kind = BV_PASS; }
        if (view == 62) { frame = BV_ANIM_TWIST_R; self.bv_kind = BV_PASS; }
        if (view == 63) { frame = BV_ANIM_JOUST; self.bv_kind = BV_BLOCK; }
        if (view == 68) { frame = BV_ANIM_DOUBLE_KNEE; self.bv_kind = BV_PASS; }
        if (view == 69) { frame = BV_ANIM_CHALLENGE; self.bv_kind = BV_BLOCK; }
        if (view == 70) { frame = BV_ANIM_FLY_L; self.bv_kind = BV_PASS; }
        if (view == 71) { frame = BV_ANIM_FLY_R; self.bv_kind = BV_PASS; }
        if (bv_display_actor == world)
        {
            BV_ResetBallRotation();
            bv_ball_state = BV_LIVE;
            bv_last_player = self;
            BV_BeginContactDisplay(self, BV_CarryPoint(self));
            if (view >= 42) bv_display_frame = frame;
        }
        bv_ball.velocity = '0 0 0';
        setorigin(bv_ball, BV_CarryPoint(self));
        self.bv_last_contact = time - 0.095;
        // A jumping swing meets the ball at once and drives through it.
        if (view == 44 || view == 45) self.bv_last_contact = time - 0.017;
        if (view == 53 || view == 63 || view == 69) self.bv_last_contact = time;
        BV_DrawContact();
    }
    if (view == 72) frame = BV_ANIM_COUNTERPRESS;
    if (view == 73) frame = BV_ANIM_COUNTERPRESS + 1;
    if (view == 74) frame = BV_ANIM_BUMP_SLIDE;
    if (view == 75) frame = BV_ANIM_WIDE_LAND_L;
    self.weaponframe = frame;
    if (time > 2 && !self.bv_handview_capture)
    {
        self.bv_handview_capture = TRUE;
        dprint("BEACH HAND VIEW frame=", ftos(frame), "\n");
        localcmd("con_notifytime 0\ncon_notifylines 0\nscr_fade 0\nscreenshot tga\n");
    }
    if (time > 2.5)
    {
        dprint("BEACH HAND VIEW DONE\n");
        localcmd("quit\n");
    }
};
