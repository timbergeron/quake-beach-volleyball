// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
.float bv_match_test_started, bv_match_test_seen, bv_match_test_capture;
.float bv_match_test_predict_at, bv_match_test_intercept_at, bv_match_test_height;
.vector bv_match_test_point;
float bv_match_test_home_contacts, bv_match_test_away_contacts;
float bv_match_test_pass, bv_match_test_set, bv_match_test_attack, bv_test_drive_sequence;
float bv_match_test_bot_set, bv_match_test_bot_attack;
entity bv_match_test_last;
entity bv_test_caller;
float bv_test_nested, bv_test_released, bv_test_hit;
float bv_test_shade, bv_test_yield, bv_test_stride, bv_test_dip, bv_test_press, bv_test_cover;
float bv_match_test_contact_at, bv_test_plant, bv_test_turn;
.float bv_test_prev_yaw, bv_test_turn_at;
.vector bv_test_prev_velocity;
.float bv_test_grounded;
float bv_test_peak_change, bv_test_serve_landed, bv_test_serve_front;
.vector bv_test_hit_origin, bv_test_plant_origin;
.float bv_test_in_flight;

// Sample before another fixed flight step can move the ball or the next
// animation target replaces the strike. The runner skins this exact pose.
void(entity player, vector contact) BV_RecordStrike =
{
    local vector delta;
    player.bv_test_hit_origin = player.origin;
    player.bv_test_in_flight = TRUE;
    delta = contact - player.origin;
    dprint("BEACH STRIKE ", ftos(player.frame), " ", ftos(delta * BV_Heading(player.angles_y)));
    dprint(" ", ftos(delta * BV_Heading(player.angles_y + 90)), " ", ftos(delta_z),
        " ", ftos(BV_AngleDelta(vectoyaw(bv_ball.velocity), player.angles_y)));
    dprint(" ", ftos(player.bv_left_handed), "\n");
};

void(entity actor) BV_ObserveMovement =
{
    local float rate;
    local vector change;
    if (actor.bv_test_turn_at && time > actor.bv_test_turn_at)
    {
        rate = fabs(BV_AngleDelta(actor.angles_y, actor.bv_test_prev_yaw)) / (time - actor.bv_test_turn_at);
        if (rate > bv_test_turn) bv_test_turn = rate;
        if (actor.bv_test_grounded && (actor.flags & FL_ONGROUND))
        {
            change = actor.velocity - actor.bv_test_prev_velocity;
            change_z = 0;
            if (vlen(change) > bv_test_peak_change) bv_test_peak_change = vlen(change);
        }
    }
    if (actor.bv_test_in_flight && (actor.flags & FL_ONGROUND))
    {
        change = actor.origin - actor.bv_test_hit_origin;
        change_z = 0;
        dprint("BEACH LAND travel ", ftos(vlen(change) * 100 / 32), "\n");
        actor.bv_test_in_flight = FALSE;
        actor.bv_test_plant_origin = actor.origin;
    }
    if (actor.bv_anim_clip == BV_ANIM_ATTACK_LAND && actor.bv_kind == BV_SPIKE)
    {
        change = actor.origin - actor.bv_test_plant_origin;
        change_z = 0;
        if (vlen(change) > 0.5) dprint("BEACH MATCH FAIL plant-slide\n");
    }
    actor.bv_test_prev_velocity = actor.velocity;
    actor.bv_test_grounded = actor.flags & FL_ONGROUND;
    actor.bv_test_prev_yaw = actor.angles_y;
    actor.bv_test_turn_at = time;
};

/* Drive normal human controls and movement through real server frames.
 * Bot movement, tosses, reach checks, gravity and ball collisions stay live.
 */
void() BV_MatchTestInput =
{
    local vector goal, delta, aim;
    local float height, action, distance, release_window;
    if (!self.bv_match_test_started)
    {
        // Start at a fixed point in the substep cycle regardless of how
        // long the renderer took to open. Only the drill inputs are seeded.
        if (time < 2) return;
        bv_accumulator = 0;
        self.bv_match_test_started = time;
        BV_StartMatch(self);
        if (cvar("bv_matchtest") == 7)
        {
            bv_match_goal = 21;
            bv_home_score = 13;
            bv_away_score = 14;
            BV_MatchPoint(1, "BALL DOWN");
        }
        if (cvar("bv_matchtest") == 6)
        {
            bv_home_score = 2;
            BV_MatchServe();
            bv_home_score = 0;
        }
        if (cvar("bv_matchtest") == 2) bv_server.bv_shot_target = '-78 58 44';
        if (cvar("bv_matchtest") == 3)
        {
            bv_server.bv_serve_style = BV_TOPSPIN_SERVE;
            BV_JumpServeFormation();
        }
        if (cvar("bv_matchtest") == 4) bv_server.bv_shot_target = '-175 0 44';
        localcmd("con_notifytime 0\ncon_notifylines 0\nscr_fade 0\n");
    }
    if (cvar("bv_matchtest") == 7)
    {
        if (bv_change_at && time - bv_change_at >= 3 && !self.bv_match_test_capture)
        {
            if (self.bv_anim_clip == BV_ANIM_DUCK && bv_opponent1.bv_anim_clip == BV_ANIM_DUCK &&
                fabs(self.origin_x) < 5 && self.view_ofs_z < 16 && bv_ball_state == BV_DEAD &&
                !BV_MatchEligible(self, self.origin))
                dprint("BEACH MATCH PASS duck-under-dead-net\n");
            else dprint("BEACH MATCH FAIL walk-under-net\n");
            self.bv_match_test_capture = TRUE;
            localcmd("screenshot tga\n");
        }
        if (bv_ends_reversed && bv_match_phase == BV_MATCH_RALLY &&
            bv_ball.origin_x > 8 && !self.bv_match_test_seen)
        {
            if (bv_home_score == 13 && bv_away_score == 15 && bv_server == bv_opponent2 &&
                bv_serving_team == -1 && bv_score_server == 1 && bv_touch_actor == bv_server &&
                bv_ball.velocity_x > 0 && self.origin_x > 0 && bv_partner.origin_x > 0 &&
                bv_opponent1.origin_x < 0 && bv_opponent2.origin_x < 0 &&
                (bv_home_receiver == self || bv_home_receiver == bv_partner))
                dprint("BEACH MATCH PASS serve-after-change-of-ends\n");
            else dprint("BEACH MATCH FAIL flipped-rally\n");
            self.bv_match_test_seen = time;
            localcmd("screenshot tga\n");
        }
        if (self.bv_match_test_seen && time > self.bv_match_test_seen + 0.3)
        {
            dprint("BEACH MATCH DONE\n");
            localcmd("quit\n");
        }
        if (time - self.bv_match_test_started > 15)
        {
            dprint("BEACH MATCH FAIL flipped-serve-timeout\n");
            localcmd("quit\n");
        }
        return;
    }
    if (bv_match_phase == BV_MATCH_SERVE && bv_server.bv_serve_contact)
        bv_server.bv_float_seed = 1;
    self.button0 = 0;
    self.button3 = 0;
    self.button2 = 0;
    self.button8 = 0;
    self.velocity_x = 0;
    self.velocity_y = 0;
    if (bv_match_phase == BV_MATCH_SERVE && bv_server == self)
    {
        self.button0 = 1;
        if (self.bv_preparing && BV_ServeTiming(self) > 0.99) self.button0 = 0;
        return;
    }
    if (bv_match_phase != BV_MATCH_RALLY) return;
    // Simulate a human taking a step toward the seam and checking the run
    // when the partner calls it. Never apply this input outside the fixture.
    if (cvar("bv_matchtest") == 4 && bv_seam_owner == bv_partner && time < bv_seam_until)
        self.velocity_y = 75;
    if (bv_home_receiver != self) return;
    /* After verifying the return, deliberately leave the next set so the
     * real floor/scoring path finishes this fixture in bounded time. */
    if (bv_match_test_away_contacts >= 3) return;
    if ((cvar("bv_matchtest") == 2 || cvar("bv_matchtest") == 4 || cvar("bv_matchtest") == 6) && bv_match_test_bot_attack) return;
    if (bv_touch_actor == self && bv_touch_team < 0) return;
    height = 44;
    action = 1;
    self.bv_arc = 0.2;
    self.bv_depth = -1;
    if (bv_touch_team < 0 && bv_touches == 1)
    {
        height = 69;
        action = 2;
        self.bv_arc = 0.05;
    }
    if (bv_touch_team < 0 && bv_touches == 2)
    {
        height = BV_ATTACK_HEIGHT;
        action = 2;
        if (cvar("bv_matchtest") == 5) action = 1;
        self.bv_depth = 0;
        self.bv_arc = 0.12;
    }
    if (time >= self.bv_match_test_predict_at || self.bv_match_test_height != height)
    {
        BV_Forecast(height);
        self.bv_match_test_point = bv_intercept;
        self.bv_match_test_intercept_at = time + bv_intercept_time;
        self.bv_match_test_predict_at = time + 0.05;
        self.bv_match_test_height = height;
    }
    bv_intercept = self.bv_match_test_point;
    bv_intercept_time = self.bv_match_test_intercept_at - time;
    if (bv_intercept_x >= -10) return;
    aim = bv_partner.origin - self.origin;
    if (bv_touch_team < 0 && bv_touches == 2) aim = '1 0 0';
    self.v_angle_y = vectoyaw(aim);
    self.v_angle_x = -10;
    self.angles_y = self.v_angle_y;
    self.fixangle = TRUE;
    goal = bv_intercept - BV_Heading(self.v_angle_y) * 17;
    if (height == BV_ATTACK_HEIGHT && cvar("bv_matchtest") == 5)
        goal = bv_intercept - '2 0 0' - BV_StrikeOffset(self, self.v_angle_y);
    delta = goal - self.origin;
    delta_z = 0;
    distance = vlen(delta);
    // Carry a drive all the way to the hitting shoulder. Stopping within
    // three units of the goal leaves a falling set beyond the fingertips.
    if (distance > 3 || (height == BV_ATTACK_HEIGHT && action == 1))
    {
        delta = normalize(delta) * BV_Clamp(distance * 6, 0, 170);
        self.velocity_x = delta_x;
        self.velocity_y = delta_y;
    }
    if (height == BV_ATTACK_HEIGHT && bv_intercept_time <
        BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800) + 0.04 &&
        bv_intercept_time > 0.13 && distance < 45 && (self.flags & FL_ONGROUND))
        self.button2 = 1;
    if (cvar("bv_matchtest") == 5 && self.bv_armed_until > time) return;
    if (action == 1) self.button0 = 1;
    else self.button3 = 1;
    release_window = 0.025;
    // Arm the drive before the falling ball enters the fingertip sweep.
    if (height == BV_ATTACK_HEIGHT && action == 1) release_window = 0.065;
    if (self.bv_preparing && fabs(BV_ReceiveError(self)) < release_window)
    {
        BV_ContactZone(self, bv_ball.origin);
        if (vlen(bv_ball.origin - bv_hand_position) < bv_hand_radius)
        {
            self.button0 = 0;
            self.button3 = 0;
        }
    }
    self.button8 = 1;
};

void() BV_MatchTestObserve =
{
    local float success, set_age;
    local vector dish;
    if (cvar("bv_matchtest") == 7) return;
    if (!bv_test_hit && bv_display_actor != world && bv_display_kind == BV_SPIKE &&
        time - bv_display_actor.bv_last_contact >= 0.012 && time - bv_display_actor.bv_last_contact <= 0.045 &&
        bv_display_frame == BV_ANIM_SPIKE && bv_display_actor.bv_anim_clip == BV_ANIM_SPIKE &&
        bv_display_world.modelindex && !bv_ball.modelindex &&
        (bv_display_actor.bv_isbot || (bv_display_view.viewmodelforclient == self &&
            vlen(bv_display_view.origin - BV_ViewContactPoint(0)) < 2)))
    {
        bv_test_hit = TRUE;
        dprint("BEACH MATCH PASS spike-palm-impact\n");
    }
    if (bv_display_actor != world && bv_display_actor.bv_isbot && bv_display_kind == BV_SET &&
        time == bv_display_actor.bv_last_contact && !bv_match_test_bot_set)
    {
        if (bv_display_actor.bv_anim_clip == BV_ANIM_SET_TOUCH ||
            bv_display_actor.bv_anim_clip == BV_ANIM_SET_TOUCH_SPLIT)
            dprint("BEACH MATCH PASS hands-up-before-set\n");
    }
    if (bv_display_actor == self && bv_display_kind == BV_SET)
    {
        set_age = time - self.bv_last_contact;
        dish = BV_SetPocket(bv_display_lane, TRUE, 0);
        if (set_age >= 0.09 && set_age <= 0.11 && bv_display_view.modelindex &&
            bv_display_view.viewmodelforclient == self && bv_display_world.nodrawtoclient == self &&
            !bv_ball.modelindex && fabs(bv_display_view.origin_z - dish_z) < 0.6 &&
            bv_display_view.origin_x > 8 && bv_display_view.origin_x < 16)
            bv_test_nested = TRUE;
    }
    if (bv_test_nested && !bv_test_released && bv_display_actor == world && bv_ball.modelindex &&
        !bv_display_view.modelindex && !bv_display_world.modelindex && bv_last_player == self)
    {
        bv_test_released = TRUE;
        dprint("BEACH MATCH PASS set-nests-and-releases\n");
    }
    if (!self.bv_match_test_started) return;
    // Observe the two-arm reload, after the toss has left the hand.
    if (bv_match_phase == BV_MATCH_SERVE && bv_server.frame >= BV_ANIM_JUMP_SERVE + 14 &&
        bv_server.frame <= BV_ANIM_JUMP_SERVE + 16) bv_test_stride = TRUE;
    if (bv_match_phase == BV_MATCH_SERVE && (bv_server.flags & FL_ONGROUND))
        bv_test_plant = bv_server.origin_x;
    if (bv_match_phase == BV_MATCH_RALLY)
    {
        if (cvar("bv_matchtest") == 3 && bv_serve_blocker == bv_server)
        {
            if (bv_server.bv_anim_clip == BV_ANIM_SERVE_LAND && (bv_server.flags & FL_ONGROUND) &&
                bv_server.velocity_x < -35 && bv_opponent1.origin_x > 120) bv_test_serve_landed = TRUE;
            if (!bv_test_serve_front && bv_test_serve_landed && bv_server.origin_x < 50 &&
                bv_server.bv_defense_role == 1 && bv_opponent1.bv_defense_role == 2 &&
                bv_opponent1.origin_x > 100)
            {
                bv_test_serve_front = TRUE;
                dprint("BEACH MATCH PASS server-lands-and-takes-net\n");
            }
        }
        BV_ObserveMovement(bv_opponent1);
        BV_ObserveMovement(bv_opponent2);
        BV_ObserveMovement(bv_partner);
        if (cvar("bv_matchtest") == 3 && bv_touch_team > 0 && bv_touches == 2)
        {
            if (bv_partner.frame >= BV_ANIM_BLOCK_LOAD + 2 && bv_partner.frame <= BV_ANIM_BLOCK_LOAD + 4)
                bv_test_dip = time;
            if (bv_test_dip && bv_partner.bv_block_started && time - bv_test_dip < 0.3)
                bv_test_press = TRUE;
            if (bv_touch_actor.bv_covering && bv_touch_actor.bv_anim_clip == BV_ANIM_COVER &&
                fabs(bv_opponent1.origin_y - bv_opponent2.origin_y) > 28)
                bv_test_cover = TRUE;
        }
        if (cvar("bv_matchtest") == 4 && bv_seam_owner != world)
        {
            if (bv_test_caller == world) bv_test_caller = bv_seam_owner;
            if (self.origin_y > -54 && bv_partner.origin_y < 54) bv_test_shade = TRUE;
            if (bv_test_shade && time > bv_seam_until && bv_test_caller == bv_seam_owner &&
                bv_test_caller.bv_preparing &&
                self.bv_preparing != bv_partner.bv_preparing &&
                vlen(self.origin - bv_partner.origin) > 35) bv_test_yield = TRUE;
        }
    }
    if (bv_touch_actor != world &&
        (bv_touch_actor != bv_match_test_last || bv_touch_actor.bv_last_contact != bv_match_test_contact_at))
    {
        if (cvar("bv_matchtest") == 4 && bv_touch_team < 0 && bv_touches == 1 &&
            !bv_match_test_home_contacts && bv_test_yield && bv_touch_actor == bv_test_caller)
            dprint("BEACH MATCH PASS shared-read-single-platform\n");
        bv_match_test_last = bv_touch_actor;
        bv_match_test_contact_at = bv_touch_actor.bv_last_contact;
        dprint("BEACH MATCH CONTACT team=", ftos(bv_touch_team),
            " touch=", ftos(bv_touches), " kind=", ftos(bv_touch_actor.bv_kind));
        dprint(" bot=", ftos(bv_touch_actor.bv_isbot), " quality=",
            ftos(bv_touch_actor.bv_quality), "\n");
        dprint("BEACH MATCH FLIGHT x=", ftos(bv_ball.origin_x),
            " z=", ftos(bv_ball.origin_z), "\n");
        dprint("BEACH MATCH SPEED x=", ftos(bv_ball.velocity_x), " y=", ftos(bv_ball.velocity_y),
            " z=", ftos(bv_ball.velocity_z), "\n");
        if (cvar("bv_matchtest") == 6 && bv_touch_actor.bv_kind == BV_SERVE)
        {
            if (bv_touch_actor.bv_serve_style == BV_JUMP_FLOAT && bv_ball_float &&
                !(bv_touch_actor.flags & FL_ONGROUND) && bv_touch_actor.origin_z > 28 &&
                bv_touch_actor.origin_z < 35 && bv_serve_blocker == bv_opponent1 &&
                vlen(bv_display_world.origin - bv_touch_actor.origin - bv_touch_actor.bv_latch_offset) < 0.5)
                dprint("BEACH MATCH PASS airborne-float-at-palm\n");
            else dprint("BEACH MATCH FAIL short-float z=", ftos(bv_touch_actor.origin_z),
                " distance=", ftos(vlen(bv_display_world.origin - bv_touch_actor.origin - bv_touch_actor.bv_latch_offset)), "\n");
        }
        if (cvar("bv_matchtest") == 3 && bv_touch_actor.bv_kind == BV_SERVE)
        {
            if (bv_test_stride && bv_test_plant >= BV_HALF_LENGTH && bv_test_plant < 284 &&
                bv_touch_actor.origin_x < bv_test_plant - 10 && bv_touch_actor.origin_x < 268)
                dprint("BEACH MATCH PASS forward-plant-and-flight\n");
            else dprint("BEACH MATCH FAIL forward-plant-and-flight\n");
            if (bv_touch_actor.bv_isbot && !(bv_touch_actor.flags & FL_ONGROUND) &&
                bv_touch_actor.bv_last_speed > 17 && bv_ball_spin_y < -80 && bv_ball_float == 0)
                dprint("BEACH MATCH PASS opponent-jump-topspin\n");
            else dprint("BEACH MATCH FAIL opponent-jump-topspin\n");
        }
        // Check the opening possession in order. A dig after a stuff block
        // starts a new three-touch sequence and cannot undo a clean drive.
        if (bv_touch_team < 0 && cvar("bv_matchtest") == 5 && bv_test_drive_sequence < 3)
        {
            if (bv_test_drive_sequence == 0 && bv_touches == 1 && bv_touch_actor == self && self.bv_kind == BV_PASS)
                bv_test_drive_sequence = 1;
            else if (bv_test_drive_sequence == 1 && bv_touches == 2 &&
                bv_touch_actor == bv_partner && bv_partner.bv_kind == BV_SET)
                bv_test_drive_sequence = 2;
            else if (bv_test_drive_sequence == 2 && bv_touches == 3 && bv_touch_actor == self &&
                self.bv_kind == BV_SPIKE && !(self.flags & FL_ONGROUND))
                bv_test_drive_sequence = 3;
            else bv_test_drive_sequence = -1;
        }
        if (bv_touch_team < 0) bv_match_test_home_contacts = bv_match_test_home_contacts + 1;
        else if (!bv_touch_actor.bv_serve_contact && bv_touches > 0)
            bv_match_test_away_contacts = bv_match_test_away_contacts + 1;
        if (bv_touch_actor == self)
        {
            if (self.bv_kind == BV_PASS) bv_match_test_pass = TRUE;
            if (self.bv_kind == BV_SET) bv_match_test_set = TRUE;
            if (self.bv_kind == BV_SPIKE || self.bv_kind == BV_ROLL) bv_match_test_attack = TRUE;
        }
        else
        {
            if (bv_touch_actor.bv_kind == BV_SET) bv_match_test_bot_set = TRUE;
            if (bv_touch_actor.bv_kind == BV_SPIKE || bv_touch_actor.bv_kind == BV_ROLL)
                bv_match_test_bot_attack = TRUE;
        }
    }
    if (self.bv_preparing && bv_match_phase == BV_MATCH_RALLY &&
        !self.bv_match_test_capture && time - self.bv_match_test_started > 1.7)
    {
        self.bv_match_test_capture = 1;
        localcmd("screenshot tga\n");
    }
    if (bv_match_phase >= BV_MATCH_POINT && !self.bv_match_test_seen)
    {
        self.bv_match_test_seen = time;
        if (cvar("bv_matchtest") == 3)
        {
            if (bv_test_press && bv_test_cover) dprint("BEACH MATCH PASS timed-dip-and-setter-cover\n");
            else dprint("BEACH MATCH FAIL dip=", ftos(bv_test_press), " cover=", ftos(bv_test_cover), "\n");
        }
        if (bv_test_turn > 0 && bv_test_turn < 481) dprint("BEACH MATCH PASS bounded-rally-turns\n");
        else dprint("BEACH MATCH FAIL turn-rate ", ftos(bv_test_turn), "\n");
        // The standard 50 Hz return includes a chase, turn and back set.
        // Allow three units/s for integer walkmove headings at full speed.
        if (cvar("bv_matchtest") == 1)
        {
            if (bv_test_peak_change > 0 && bv_test_peak_change <= 36)
                dprint("BEACH MATCH PASS smooth-ground-recovery\n");
            else dprint("BEACH MATCH FAIL ground-change ", ftos(bv_test_peak_change), "\n");
        }
        success = FALSE;
        if (bv_match_test_pass && bv_match_test_attack && bv_match_test_bot_set &&
            bv_match_test_away_contacts >= 3 && bv_match_test_bot_attack)
            success = TRUE;
        if (cvar("bv_matchtest") == 2 || cvar("bv_matchtest") == 4 || cvar("bv_matchtest") == 6)
        {
            success = FALSE;
            if (bv_match_test_set && bv_match_test_bot_attack && bv_match_test_home_contacts >= 3)
                success = TRUE;
        }
        // A hard manual drive can hit the tape before an opponent can
        // return it. Require the actual human three-touch sequence.
        if (cvar("bv_matchtest") == 5)
        {
            success = FALSE;
            if (bv_test_drive_sequence == 3 && bv_test_hit)
            {
                success = TRUE;
                dprint("BEACH MATCH PASS live-first-person-drive\n");
            }
        }
        else if (success) dprint("BEACH MATCH PASS live-receive-set-attack-return\n");
        if (!success) dprint("BEACH MATCH FAIL live-rally-sequence\n");
        if (bv_home_score + bv_away_score == 1) dprint("BEACH MATCH PASS point-scored-once\n");
        else dprint("BEACH MATCH FAIL point-score\n");
        localcmd("screenshot tga\n");
    }
    if (self.bv_match_test_seen && time > self.bv_match_test_seen + 0.3)
    {
        dprint("BEACH MATCH DONE\n");
        localcmd("quit\n");
    }
    if (time - self.bv_match_test_started > 18)
    {
        dprint("BEACH MATCH FAIL timeout\n");
        localcmd("quit\n");
    }
};
