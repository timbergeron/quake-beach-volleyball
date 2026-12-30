// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
var float autocvar_bv_bot_speed = 155;
vector bv_intercept;
float bv_intercept_time;
float bv_bot_plan_at;

/* Forecast a descending contact using the same drag, wind, spin and net
 * response as live play. This guides feet; it never changes the live ball.
 */
void(float height) BV_Forecast =
{
    local vector position, flight_velocity, spin, old;
    local float age, fraction, floating, phase;
    position = bv_ball.origin;
    flight_velocity = bv_ball.velocity;
    spin = bv_ball_spin;
    floating = bv_ball_float;
    phase = bv_ball_phase;
    age = 0;
    while (age < 4)
    {
        old = position;
        BV_IntegrateFlight(position, flight_velocity, spin, BV_STEP * 2, floating, phase);
        position = bv_step_position;
        flight_velocity = bv_step_velocity;
        spin = bv_step_spin;
        phase = bv_step_phase;
        age = age + BV_STEP * 2;
        if (BV_NetSweep(old, position))
        {
            position = bv_net_position + bv_net_normal * 0.01;
            flight_velocity = BV_Reflect(flight_velocity, bv_net_normal, 0.22, 0.65);
            spin = spin * 0.4;
            floating = floating * 0.4;
        }
        if (flight_velocity_z < 0 && position_z <= height)
        {
            fraction = 1;
            if (old_z > height && old_z != position_z)
                fraction = BV_Clamp((old_z - height) / (old_z - position_z), 0, 1);
            bv_intercept = old + (position - old) * fraction;
            bv_intercept_time = age - BV_STEP * 2 * (1 - fraction);
            return;
        }
    }
    bv_intercept = position;
    bv_intercept_time = age;
};

/* Correct the ordinary ballistic estimate for drag. The result is still a
 * launch flight_velocity: every later frame is integrated and can hit the net.
 */
vector(vector contact, vector target, float apex, vector spin) BV_AimArcSpin =
{
    local vector launch, position, flight_velocity, active_spin, correction;
    local float iteration, age;
    launch = BV_BallisticVelocity(contact, target, apex);
    iteration = 0;
    while (iteration < 2)
    {
        position = contact;
        flight_velocity = launch;
        active_spin = spin;
        age = 0;
        while (age < 3)
        {
            BV_Integrate(position, flight_velocity, active_spin, BV_STEP * 2);
            position = bv_step_position;
            flight_velocity = bv_step_velocity;
            active_spin = bv_step_spin;
            age = age + BV_STEP * 2;
            if (flight_velocity_z < 0 && position_z <= target_z) break;
        }
        correction = (target - position) * (1 / BV_Clamp(age, 0.1, 3));
        correction_z = 0;
        launch = launch + correction;
        iteration = iteration + 1;
    }
    return launch;
};

vector(vector contact, vector target, float apex) BV_AimArc =
{
    return BV_AimArcSpin(contact, target, apex, '0 0 0');
};

/* Time to move into hand reach, including slower recovery movement and the
 * point at which another contact is allowed. No actor is moved by this query.
 */
float(entity actor, vector point, float reach) BV_ArrivalTime =
{
    local vector delta;
    local float distance, speed, recovery, duration;
    if (actor == world) return 4;
    delta = point - actor.origin;
    delta_z = 0;
    distance = BV_Clamp(vlen(delta) - reach, 0, 2048);
    speed = 185;
    if (actor.bv_isbot) speed = BV_Clamp(autocvar_bv_bot_speed, 80, 220);
    recovery = BV_Clamp(actor.bv_recover_until - time, 0, 4);
    duration = distance / speed;
    if (recovery > 0)
    {
        if (distance <= speed * 0.65 * recovery) duration = distance / (speed * 0.65);
        else duration = recovery + (distance - speed * 0.65 * recovery) / speed;
        if (duration < recovery) duration = recovery;
    }
    return duration;
};

void(entity player, vector contact, vector target, float kind) BV_BotTargetShot =
{
    local vector travel, heading;
    local float duration;
    bv_shot_kind = kind;
    travel = target - contact;
    travel_z = 0;
    heading = normalize(travel);
    if (vlen(heading) < 0.5) heading = BV_Heading(player.v_angle_y);
    bv_shot_spin = '0 0 0';
    if (bv_shot_kind == BV_SPIKE)
    {
        // FIVB-style topspin drive: dips sharply after clearing the tape.
        duration = BV_Clamp(vlen(travel) / 515, 0.40, 1.15);
        bv_shot_spin = BV_Cross('0 0 1', heading) * 44;
        bv_shot_velocity = (target - contact) * (1 / duration);
        bv_shot_velocity_z = bv_shot_velocity_z +
            (BV_Clamp(autocvar_bv_gravity, 100, 800) + 52) * duration * 0.5;
    }
    else if (bv_shot_kind == BV_ROLL)
    {
        // High dipping roll / rainbow shot over a committed blocker.
        bv_shot_spin = BV_Cross('0 0 1', heading) * 28;
        bv_shot_velocity = BV_AimArcSpin(contact, target,
            BV_Clamp(contact_z + 28, BV_NET_HEIGHT + 38, 232), bv_shot_spin);
    }
    else bv_shot_velocity = BV_AimArc(contact, target, player.bv_shot_apex);
    if (vlen(bv_shot_velocity) > 600)
        bv_shot_velocity = normalize(bv_shot_velocity) * 600;
};

/* Validate the actual graded flight, then score the earliest interception
 * available to either defender throughout its descending receive window.
 * A positive margin means the ball arrives before their estimated reach.
 * Simulation is bounded and occurs once at an attack contact, not every frame.
 */
float(vector contact, vector launch, vector spin, float side) BV_AttackScore =
{
    local entity first, second;
    local vector position, flight_velocity, previous;
    local float age, margin, candidate;
    BV_Predict(contact, launch, spin);
    if (bv_predict_net || bv_predict_under_net || bv_predict_antenna || bv_flight_time >= 4 ||
        bv_landing_x * side >= -BV_RADIUS ||
        fabs(bv_landing_x) > BV_HALF_LENGTH - 8 ||
        fabs(bv_landing_y) > BV_HALF_WIDTH - 8) return -10000;
    first = bv_match_owner;
    second = bv_partner;
    if (side == BV_HomeEnd())
    {
        first = bv_opponent1;
        second = bv_opponent2;
    }
    position = contact;
    flight_velocity = launch;
    age = 0;
    margin = 4;
    while (age < bv_flight_time)
    {
        previous = position;
        BV_Integrate(position, flight_velocity, spin, BV_STEP * 2);
        position = bv_step_position;
        flight_velocity = bv_step_velocity;
        spin = bv_step_spin;
        age = age + BV_STEP * 2;
        // Read the defender's committed hands, including jump expiry. A roll
        // above them or a cut outside their lane remains a genuine opening.
        if (BV_BlockSweep(first, previous, position, age)) return -4;
        if (BV_BlockSweep(second, previous, position, age)) return -4;
        if (position_x * side < 0 && flight_velocity_z < 0 && position_z <= 72)
        {
            candidate = BV_ArrivalTime(first, position, 30) + 0.12 - age;
            if (candidate < margin) margin = candidate;
            candidate = BV_ArrivalTime(second, position, 30) + 0.12 - age;
            if (candidate < margin) margin = candidate;
        }
    }
    return margin;
};

void(entity player, vector contact) BV_ChooseAttack =
{
    local vector target, best_target, best_launch, best_spin, best_aim, original_aim;
    local float side, i, kind, score, best_score, best_kind;
    side = BV_Team(player);
    original_aim = player.bv_aim;
    best_score = -10001;
    best_kind = BV_ROLL;
    best_target = player.bv_shot_target;
    best_launch = '0 0 0';
    best_spin = '0 0 0';
    best_aim = original_aim;
    BV_GradeContact(player, contact);
    i = 0;
    while (i < 12)
    {
        target = '0 0 3.4';
        target_x = -side * 80;
        if (i >= 3 && i < 6) target_x = -side * 220;
        target_y = -92 + (i - floor(i / 3) * 3) * 92;
        kind = BV_SPIKE;
        if (i >= 6 && i < 9)
        {
            kind = BV_ROLL;
            target_x = -side * 68;
        }
        else if (i >= 9)
        {
            // Deep FIVB rainbow/roll over a committed block into the open corner.
            kind = BV_ROLL;
            target_x = -side * 212;
        }
        player.bv_aim = normalize(target - contact);
        player.bv_aim_z = 0;
        player.bv_aim = normalize(player.bv_aim);
        BV_BotTargetShot(player, contact, target, kind);
        BV_ApplyContact(player, contact);
        score = BV_AttackScore(contact, bv_contact_velocity, bv_contact_spin, side);
        if (score > best_score)
        {
            best_score = score;
            best_kind = kind;
            best_target = target;
            best_launch = bv_shot_velocity;
            best_spin = bv_shot_spin;
            best_aim = player.bv_aim;
        }
        i = i + 1;
    }
    /* If poor reach or wind leaves every attack unsafe, give the ball a high
     * central roll. It still follows the same quality loss and live physics.
     */
    if (best_score == -10000)
    {
        best_target = '0 0 3.4';
        best_target_x = -side * 145;
        best_kind = BV_ROLL;
        player.bv_aim = normalize(best_target - contact);
        player.bv_aim_z = 0;
        player.bv_aim = normalize(player.bv_aim);
        BV_BotTargetShot(player, contact, best_target, best_kind);
        best_launch = bv_shot_velocity;
        best_spin = bv_shot_spin;
        best_aim = player.bv_aim;
    }
    player.bv_shot_target = best_target;
    player.bv_aim = best_aim;
    bv_shot_kind = best_kind;
    bv_shot_velocity = best_launch;
    bv_shot_spin = best_spin;
};

void(entity player, vector contact) BV_BotBuildShot =
{
    local float kind;
    kind = player.bv_plan_kind;
    if (player.bv_serve_contact) kind = BV_SERVE;
    if (kind == BV_SPIKE) BV_ChooseAttack(player, contact);
    else BV_BotTargetShot(player, contact, player.bv_shot_target, kind);
};

entity(vector position, float side, float shirt) BV_SpawnBot =
{
    local entity actor;
    actor = spawn();
    actor.classname = "player";
    actor.bv_isplayer = TRUE;
    actor.bv_isbot = TRUE;
    actor.bv_assisted = TRUE;
    actor.bv_arc = 0.35;
    actor.bv_serve_style = BV_FLOAT_SERVE;
    actor.bv_footing = 1;
    actor.health = 100;
    actor.movetype = MOVETYPE_STEP;
    actor.solid = SOLID_BBOX;
    actor.flags = FL_ONGROUND;
    actor.gravity = BV_Clamp(autocvar_bv_gravity, 100, 800) /
        BV_Clamp(cvar("sv_gravity"), 1, 2000);
    actor.bv_last_contact = -1;
    actor.bv_goal = position;
    actor.v_angle_y = 0;
    if (side > 0)
    {
        actor.v_angle_y = 180;
    }
    actor.angles_y = actor.v_angle_y;
    BV_ResetAnimation(actor);
    // Kits share one mesh: 0 and 1 are the home shirts, 2 and 3 the away pair.
    actor.skin = shirt;
    BV_EquipAthlete(actor);
    setorigin(actor, position);
    return actor;
};

entity(float side, vector point) BV_SelectReceiver =
{
    local entity first, second, yielding;
    first = bv_match_owner;
    second = bv_partner;
    if (side != BV_HomeEnd())
    {
        first = bv_opponent1;
        second = bv_opponent2;
    }
    if (bv_touch_team == side && bv_touches > 0 && !bv_touch_was_block)
    {
        if (bv_touches >= 3) return world;
        if (bv_touch_actor == first) return second;
        return first;
    }
    if (bv_touch_team == -side && !bv_touches && point_x * side > 0)
    {
        if (bv_seam_owner != world) return bv_seam_owner;
        if (fabs(point_y) < 24 && fabs(BV_ArrivalTime(first, point, 30) -
            BV_ArrivalTime(second, point, 30)) < 0.2)
        {
            bv_seam_owner = first;
            if (!first.bv_preparing && BV_ArrivalTime(second, point, 30) <
                BV_ArrivalTime(first, point, 30)) bv_seam_owner = second;
            // Fast seam serves leave both receivers reaching low. The
            // second player checks the arms without ever arming a pass.
            bv_seam_until = time + BV_Clamp(bv_intercept_time - 0.38, 0, 0.22);
            if (bv_intercept_time <= 0.6 && bv_intercept_time > 0 &&
                vlen(first.origin - point) < 85 && vlen(second.origin - point) < 85)
            {
                bv_seam_until = time + BV_Clamp(bv_intercept_time, 0.12, 0.44);
                bv_seam_owner.bv_low_until = bv_seam_until + 0.22;
                bv_seam_owner.bv_seam_frame = BV_ANIM_SEAM_R;
                if ((point - bv_seam_owner.origin) * BV_Heading(bv_seam_owner.angles_y + 90) > 0)
                    bv_seam_owner.bv_seam_frame = BV_ANIM_SEAM_L;
                yielding = first;
                if (first == bv_seam_owner) yielding = second;
                if (yielding.bv_isbot) yielding.bv_yield_at = bv_seam_until - 0.12;
            }
            return bv_seam_owner;
        }
    }
    if (first.bv_dive_until > time) return first;
    if (second.bv_dive_until > time) return second;
    if (BV_ArrivalTime(first, point, 30) <= BV_ArrivalTime(second, point, 30) + 0.08)
        return first;
    return second;
};

// Defenders can see the non-passer leave the sand under a tight ball.
// The setter's private choice is deliberately absent from this read.
float(entity actor) BV_JumpThreat =
{
    return actor != bv_touch_actor && !(actor.flags & FL_ONGROUND) &&
        actor.bv_dive_until <= time && fabs(actor.origin_x) < 86 &&
        fabs(actor.origin_y - bv_ball.origin_y) < 44 &&
        fabs(bv_ball.origin_x) < 78 && bv_ball.origin_z > BV_NET_HEIGHT;
};

entity(float side) BV_OpposingJumper =
{
    local entity first, second;
    first = bv_match_owner; second = bv_partner;
    if (side == BV_HomeEnd()) { first = bv_opponent1; second = bv_opponent2; }
    if (BV_JumpThreat(first)) return first;
    if (BV_JumpThreat(second)) return second;
    return world;
};

// A second effort starts only after the first jump has actually landed.
// Keep the original cooldown for a touch, a fake or a set in the same lane.
void(entity actor) BV_ReplantBlock =
{
    if (!actor.bv_isbot || !actor.bv_first_block || actor.bv_block_contacted ||
        actor.bv_replant_at || !(actor.flags & FL_ONGROUND) || bv_touches != 2 ||
        bv_touch_team == BV_Team(actor) || bv_ball_state != BV_LIVE ||
        bv_last_player == world || bv_last_player.bv_kind != BV_SET ||
        fabs(bv_ball.origin_y - actor.bv_block_lane) < 18) return;
    actor.bv_replant_at = time;
    actor.bv_block_step = 0;
    actor.bv_jump_ready = time + 0.18;
};

/* Assign a front player and a court defender while the opponents build an
 * attack. Read the visible set, not the attacker's chosen future shot. Once
 * airborne the blocker keeps the lane; the partner covers the open diagonal.
 */
void(float side) BV_PlanDefense =
{
    local entity first, second, blocker, cover, hitter;
    local vector point;
    local float active, lane, peak, redirect, contest;
    first = bv_match_owner; second = bv_partner;
    if (side != BV_HomeEnd()) { first = bv_opponent1; second = bv_opponent2; }
    active = FALSE;
    if (bv_touch_team == -side && bv_touches >= 2 && !bv_serve_pending &&
        bv_ball_state == BV_LIVE && bv_ball.origin_x * side < 65)
        active = TRUE;
    if (bv_touch_team == -side && bv_touches == 1 && !bv_touch_was_block &&
        !bv_serve_pending && bv_ball_state == BV_LIVE)
        active = BV_OpposingJumper(side) != world;
    redirect = BV_DroppingPass(side);
    contest = BV_TapeDrop();
    if (redirect || contest) active = TRUE;
    if (!active)
    {
        first.bv_hedge = second.bv_hedge = FALSE;
        first.bv_defense_role = second.bv_defense_role = 0;
        first.bv_peel_until = second.bv_peel_until = 0;
        if (first.bv_isbot) first.bv_blocking = FALSE;
        if (second.bv_isbot) second.bv_blocking = FALSE;
        return;
    }
    blocker = first; cover = second;
    // Landing clears the old block state. Keep the front player on the
    // second effort even if the partner still holds the cover assignment.
    if (second.bv_replant_at || second.bv_defense_role == 1 ||
        (!first.bv_defense_role && fabs(second.origin_x) < fabs(first.origin_x)))
    { blocker = second; cover = first; }
    // Retain the serve assignment through the first attack, including a
    // jump on two. Once a touch comes back, proximity takes over again.
    if (bv_serve_blocker == first && side == bv_serving_team)
    { blocker = first; cover = second; }
    if (bv_serve_blocker == second && side == bv_serving_team)
    { blocker = second; cover = first; }
    if (!first.bv_isbot && first.bv_blocking && !second.bv_block_started)
    { blocker = first; cover = second; }
    if (contest && blocker == bv_touch_actor)
    {
        blocker = cover;
        cover = bv_touch_actor;
    }
    blocker.bv_defense_role = 1; cover.bv_defense_role = 2;
    if (contest) BV_Forecast(92);
    else if (redirect) BV_Forecast(101);
    else BV_Forecast(BV_ATTACK_HEIGHT);
    // Read a descending set or a jump on two. Keep the last read through
    // impact, but never start a fresh hop on an already struck ball.
    if (bv_touches < 3 && bv_intercept_time > 0 && bv_intercept_time <= 0.34 &&
        bv_ball.origin_x * side < 0 && cover.bv_read_at < time - 0.38)
        cover.bv_read_at = time + bv_intercept_time;
    point = bv_intercept;
    lane = BV_Clamp(point_y, -96, 96);
    if (blocker.bv_block_started) lane = blocker.bv_block_lane;
    // Stay between threats on a visible two-hand gather. Do not consult
    // the setter's decision. Release the outside foot as the hands open.
    blocker.bv_hedge = FALSE;
    if (blocker.bv_isbot && (blocker.flags & FL_ONGROUND) && bv_touches == 1 &&
        !contest && !redirect && bv_touch_team == -side)
    {
        hitter = BV_OpposingJumper(side);
        if (hitter != world && bv_touch_actor != world &&
            fabs(hitter.origin_y - bv_touch_actor.origin_y) > 46 &&
            (hitter.bv_anim_clip == BV_ANIM_SET_LOAD || hitter.bv_anim_clip == BV_ANIM_SET_TOUCH))
        {
            blocker.bv_hedge = TRUE;
            lane = lane + BV_Clamp(bv_touch_actor.origin_y - lane, -22, 22);
        }
    }
    if (blocker.bv_isbot)
    {
        blocker.bv_preparing = 0; blocker.bv_armed_until = 0;
        blocker.bv_goal = '0 0 24';
        blocker.bv_goal_x = side * 22;
        if (redirect)
            blocker.bv_goal_x = side * BV_Clamp(point_x * side + 9.5, 20, 38);
        blocker.bv_goal_y = lane;
        if (!blocker.bv_block_started)
        {
            blocker.v_angle_y = 0;
            if (side > 0) blocker.v_angle_y = 180;
            blocker.angles_y = blocker.v_angle_y;
        }
        else
        {
            blocker.v_angle_y = vectoyaw(blocker.bv_block_normal);
            blocker.angles_y = blocker.v_angle_y;
        }
        if (blocker.flags & FL_ONGROUND)
        {
            blocker.bv_block_started = 0;
            blocker.bv_block_contacted = FALSE;
        }
        // Show hands, then back off a set too deep to stuff or a late
        // jump on two outside our reach. Read the flight, not the shot choice.
        if (blocker.bv_hedge)
        {
            blocker.bv_block_jump_at = 0;
            blocker.bv_peel_until = 0;
            BV_BeginBlock(blocker);
        }
        else if ((blocker.flags & FL_ONGROUND) && bv_ball.origin_x * side < 0 &&
            ((bv_touches == 2 && point_x * side < -105 && bv_intercept_time < 0.75) ||
             (bv_touches == 1 && fabs(lane - blocker.origin_y) > 42 &&
              bv_intercept_time < 0.32)))
        {
            if (!blocker.bv_peel_until) blocker.bv_peel_until = time + 0.55;
            blocker.bv_blocking = FALSE;
            blocker.bv_block_jump_at = 0;
            blocker.bv_goal_x = side * 86;
            blocker.bv_goal_y = BV_Clamp(lane, -88, 88);
            blocker.v_angle_y = vectoyaw(bv_ball.origin - blocker.origin);
        }
        else if (BV_CanBlock(blocker) || (contest && BV_CanPress(blocker)))
        {
            blocker.bv_peel_until = 0;
            BV_BeginBlock(blocker);
            peak = BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800);
            blocker.bv_block_jump_at = time + bv_intercept_time - peak - 0.12;
            if (redirect || contest) blocker.bv_block_jump_at = time + bv_intercept_time - peak;
            if ((blocker.flags & FL_ONGROUND) && time >= blocker.bv_jump_ready &&
                vlen(blocker.bv_goal - blocker.origin) < 16 &&
                (!blocker.bv_replant_at || (bv_intercept_time > 0.19 &&
                 fabs(blocker.bv_goal_y - blocker.origin_y) < 9 && fabs(blocker.velocity_y) < 105)) &&
                ((blocker.bv_block_jump_at < time && bv_intercept_time > 0.08) ||
                 (bv_ball.velocity_x * side > 80 && fabs(bv_ball.origin_x) < 90)))
            {
                blocker.velocity_z = BV_JumpSpeed();
                blocker.flags = blocker.flags - (blocker.flags & FL_ONGROUND);
                blocker.bv_takeoff_at = time;
                blocker.bv_jump_ready = time + 1;
                BV_BeginBlock(blocker);
            }
        }
    }
    // Once the ball crosses, ordinary receiver selection takes over so the
    // covering player can dig a short ball instead of staying at a waypoint.
    if (cover.bv_isbot && bv_ball.origin_x * side < 6)
    {
        cover.bv_preparing = 0; cover.bv_armed_until = 0;
        cover.bv_blocking = FALSE;
        cover.bv_goal = '0 0 24';
        cover.bv_goal_x = side * 145;
        cover.bv_goal_y = -58;
        if (lane < -18) cover.bv_goal_y = 58;
        if (fabs(lane) <= 18 && cover.origin_y > 0) cover.bv_goal_y = 58;
        // The first pass can be attacked directly. Read only the visible
        // jump and plant, never the eventual choice of hit versus set.
        if (bv_touches == 1 && !contest && !redirect)
        {
            hitter = BV_OpposingJumper(side);
            if (hitter != world && bv_intercept_time >= 0 && bv_intercept_time < 0.38)
            {
                cover.bv_goal_x = side * 156;
                cover.bv_goal_y = BV_Clamp(-0.7 * hitter.origin_y + 0.38 * hitter.velocity_y, -96, 96);
            }
        }
        // Read the visible approach across the block, without consulting
        // shot intent. Only commit when the hitter is in range and airborne.
        if (bv_touches == 2 && bv_intercept_time > 0 && bv_intercept_time < 0.36)
        {
            hitter = bv_opponent1;
            if (side != BV_HomeEnd()) hitter = bv_match_owner;
            if (hitter == bv_touch_actor)
            {
                hitter = bv_opponent2;
                if (side != BV_HomeEnd()) hitter = bv_partner;
            }
            if (!(hitter.flags & FL_ONGROUND) && fabs(hitter.origin_y - lane) < 48 &&
                fabs(hitter.origin_x - point_x) < 54 && fabs(hitter.velocity_y) > 32)
            {
                cover.bv_goal_y = BV_Clamp(lane + hitter.velocity_y * 0.65, -103, 103);
                cover.bv_goal_x = side * 161;
            }
        }
        cover.v_angle_y = vectoyaw(bv_ball.origin - cover.origin);
        cover.angles_y = cover.v_angle_y;
    }
};

void(entity actor) BV_FinishBotDive =
{
    if (actor.bv_dive_until > 0 && actor.bv_dive_until <= time)
    {
        actor.bv_getup_at = actor.bv_dive_until;
        actor.bv_dive_until = 0;
        actor.bv_finish_started = 0;
        actor.bv_preparing = 0;
        actor.bv_armed_until = 0;
        /* Missing the ball carries the same commitment as making the dig. */
        if (actor.bv_recover_until < actor.bv_dive_ready)
        {
            actor.bv_recover_until = actor.bv_dive_ready;
            actor.bv_recovery = 0.67;
        }
    }
};

// Only a live team ball earns a pursuit beyond the normal defensive lane.
float(float side) BV_PursuitWidth =
{
    if (bv_touch_team == side && bv_touches > 0 && bv_touches < 3 && !bv_serve_pending)
        return 208;
    return 112;
};

float(entity actor, float side) BV_TryBotDive =
{
    local vector normal_point, point, delta, heading;
    local float normal_time, duration, distance;
    if (!(actor.flags & FL_ONGROUND) || time < actor.bv_dive_ready ||
        time < actor.bv_recover_until || actor.bv_dive_until > time ||
        !BV_MatchEligible(actor, bv_intercept)) return FALSE;
    if (BV_ArrivalTime(actor, bv_intercept, 30) <= bv_intercept_time + 0.04) return FALSE;
    normal_point = bv_intercept;
    normal_time = bv_intercept_time;
    if (bv_touch_was_block && bv_touch_team == side && bv_ball.origin_z > 37)
        BV_Forecast(37);
    else BV_Forecast(26);
    point = bv_intercept;
    duration = bv_intercept_time;
    bv_intercept = normal_point;
    bv_intercept_time = normal_time;
    if (duration < 0.1 || duration > 0.48 || point_x * side < 28 ||
        point_x * side > BV_HALF_LENGTH || fabs(point_y) > BV_PursuitWidth(side)) return FALSE;
    if (point_x * side > 222 && bv_touch_team != side)
    {
        BV_PredictFlight(bv_ball.origin, bv_ball.velocity, bv_ball_spin, bv_ball_float, bv_ball_phase);
        if (!BV_InCourt(bv_landing)) return FALSE;
    }
    delta = point - actor.origin;
    delta_z = 0;
    heading = normalize(delta);
    distance = vlen(delta) - 17;
    if (distance <= BV_Clamp(autocvar_bv_bot_speed, 80, 220) * duration + 14 ||
        distance > 250 * duration + 14) return FALSE;
    // A lateral save keeps the chest toward the play.
    actor.v_angle_y = 0;
    if (side > 0) actor.v_angle_y = 180;
    actor.bv_skid_at = 0;
    BV_SetDiveDirection(actor, heading);
    // Stop a forearm's reach short. Side slides keep an open chest.
    delta = BV_ReboundPoint(BV_DiveFrame(actor), FALSE);
    if (actor.bv_pancake) delta_y = delta_y * BV_HandSign(actor);
    BV_Forecast(24 + delta_z);
    point = bv_intercept;
    bv_intercept = normal_point;
    bv_intercept_time = normal_time;
    delta_z = 0;
    heading = point - actor.origin;
    heading_z = 0;
    heading = normalize(heading);
    actor.bv_dive_direction = heading;
    actor.v_angle_y = vectoyaw(heading) - vectoyaw(delta);
    actor.bv_goal = point - heading * vlen(delta);
    actor.bv_goal_x = side * BV_Clamp(actor.bv_goal_x * side, 28, 248);
    actor.bv_goal_z = 24;
    actor.velocity = heading * 250 + '0 0 55';
    actor.flags = actor.flags - (actor.flags & FL_ONGROUND);
    actor.bv_dive_until = time + 0.48;
    actor.bv_dive_ready = time + 1.15;
    actor.bv_footing = 0;
    return TRUE;
};

/* Attackers wait behind the hitting point and run in, so the last two steps
 * end at takeoff. The run-in is skipped unless there is time for all of it,
 * and nobody backs away from the spot once the ball is on its way down.
 */
float(float arrival) BV_ApproachWait =
{
    return arrival - BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800) - 0.04;
};

vector(entity actor, float side) BV_ApproachOffset =
{
    local vector offset, delta;
    local float wait, speed, room, brake, plant;
    speed = BV_Clamp(autocvar_bv_bot_speed, 80, 220);
    // Lead by half a plan tick plus 60 ms to brake on sand. The ankle
    // moves 10.5 units under the hips between heel strike and the close.
    wait = BV_ApproachWait(bv_intercept_time) - 0.10;
    brake = (1 - BV_APPROACH_LONG) * BV_ATTACK_APPROACH;
    plant = (1 - BV_APPROACH_CLOSE) * BV_ATTACK_APPROACH;
    offset = '0 0 0';
    offset_x = side * (speed * 0.9 * BV_Clamp(wait - brake, 0, 0.5) +
        10.5 * BV_Clamp((wait - plant) / (brake - plant), 0, 1) +
        2.5 * BV_Clamp((wait - plant + 0.14) / 0.14, 0, 1));
    delta = actor.bv_goal - actor.origin;
    delta_z = 0;
    room = wait * speed;
    if (vlen(delta) > room) return '0 0 0';
    // Back off only as far as leaves time to stop and run in again. Easing
    // the start point in, rather than dropping it, keeps the feet going one way.
    offset_x = side * BV_Clamp(fabs(offset_x), 0, (room * 0.8 + vlen(delta)) * 0.5);
    delta = delta + offset;
    // If the hitter is already closer, shorten the run-in instead of
    // stepping backwards to recreate a step that was skipped.
    if (wait < 0.8 && delta_x * side > 0)
        offset_x = side * BV_Clamp((actor.origin_x - actor.bv_goal_x) * side, 0, fabs(offset_x));
    // Keep the outside shoulder open until the last two steps. Spend
    // only the distance left after allowing for the normal run-up.
    if (actor.bv_open_side && wait > brake)
    {
        delta_z = 0;
        offset_y = actor.bv_open_side * BV_Clamp(room - vlen(delta), 0, 32) *
            BV_Smooth((wait - brake) / 0.48);
    }
    return offset;
};

float(entity defender, vector point) BV_CoversLane =
{
    return fabs(defender.origin_x) < 48 && fabs(defender.origin_y - point_y) < 27;
};

float(float side, vector point) BV_BlockThreat =
{
    if (side != BV_HomeEnd()) return BV_CoversLane(bv_match_owner, point) || BV_CoversLane(bv_partner, point);
    return BV_CoversLane(bv_opponent1, point) || BV_CoversLane(bv_opponent2, point);
};

// Preserve the ordinary setting forecast for the teammate and any fallback.
// Both options use the same approach and jump, even against a late block.
void(entity actor, float side) BV_SecondBall =
{
    local vector takeoff;
    local float peak;
    BV_Forecast(BV_ATTACK_HEIGHT);
    peak = BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800);
    takeoff = bv_intercept;
    takeoff_x = takeoff_x + side * 17;
    if (!actor.bv_on_two && bv_intercept_x * side >= 25 && bv_intercept_x * side <= 56 &&
        fabs(bv_intercept_y) < 105 && bv_intercept_z >= BV_ATTACK_HEIGHT - 0.1 &&
        bv_intercept_time >= peak - 0.06 && time + bv_intercept_time - peak >= actor.bv_jump_ready &&
        BV_ArrivalTime(actor, takeoff, 10) <= bv_intercept_time - peak + 0.08)
    {
        actor.bv_on_two = BV_SPIKE;
        if (BV_BlockThreat(side, bv_intercept)) actor.bv_on_two = BV_SET;
        // A clear, moving approach can show the hit before takeoff. Retain
        // the two-hand disguise on a short adjustment or a covered lane.
        actor.bv_early_swing = FALSE;
        if (actor.bv_on_two == BV_SPIKE &&
            (actor.velocity_x * side < -44 || fabs(actor.velocity_y) > 65)) actor.bv_early_swing = TRUE;
    }
};

// Estimate how much of the approach will still be left at release.
// Give a late hitter a higher, deeper ball without chasing them to the line.
float(entity hitter, float side, float arrival) BV_SetDelay =
{
    local vector plant;
    plant = hitter.origin;
    plant_x = side * 76;
    plant_y = BV_Clamp(plant_y, -80, 80);
    return BV_Smooth((BV_ArrivalTime(hitter, plant, 8) - arrival - 0.15) / 0.65);
};

void(entity actor, float side, float forecast) BV_PlanBot =
{
    local entity receiver, partner;
    local vector point, heading, target, set_point;
    local float kind, height, width, set_time, arrival, drift, low_second, chest, knees, delay;
    drift = 0;
    BV_FinishBotDive(actor);
    if ((actor.flags & FL_ONGROUND) && actor.bv_block_started)
    {
        BV_ReplantBlock(actor);
        if (!actor.bv_block_contacted && bv_ball_state == BV_LIVE)
            actor.bv_open_until = time + 0.72;
        BV_ResetBlock(actor);
    }
    if (actor.bv_replant_at && (time > actor.bv_replant_at + 0.85 || bv_touches != 2 ||
        bv_touch_team == side)) actor.bv_replant_at = 0;
    if (actor.bv_transition && (bv_touch_team != side || bv_touches != 1 ||
        bv_touch_was_block || bv_touch_actor == actor)) actor.bv_transition = FALSE;
    kind = BV_PASS;
    height = 44;
    if (bv_touch_team == side && bv_touches == 1)
    {
        kind = BV_SET;
        height = 69;
    }
    if (bv_touch_team == side && bv_touches == 2)
    {
        kind = BV_SPIKE;
        height = BV_ATTACK_HEIGHT;
    }
    // A deep falling brush leaves the defender a second touch below
    // setting height. Use the pass forecast so a flying save is available.
    if (kind == BV_SET && bv_touch_was_block && bv_ball.origin_x * side > 160 &&
        bv_ball.velocity_z < 0 && bv_ball.origin_z < 80)
    {
        kind = BV_PASS;
        height = 44;
    }
    width = BV_PursuitWidth(side);
    if (forecast) BV_Forecast(height);
    // A shank needs a lower platform and a later interception than a
    // conventional set or third-ball jump. Both bots reuse this forecast.
    if (width > 112 && fabs(bv_intercept_y) > 112)
    {
        kind = BV_PASS;
        if (forecast) BV_Forecast(44);
    }
    point = bv_intercept;
    receiver = BV_SelectReceiver(side, point);
    if (bv_touch_team != side && point_x * side > 0 &&
        (fabs(point_y) > BV_HALF_WIDTH || (fabs(point_y) > 105 && point_y * bv_ball.velocity_y > 0)))
    {
        BV_PredictFlight(bv_ball.origin, bv_ball.velocity, bv_ball_spin, bv_ball_float, bv_ball_phase);
        if (!BV_InCourt(bv_landing)) receiver = world;
    }
    if (width > 112 && fabs(point_y) > 112 &&
        (fabs(point_y) > width || point_x * side < 28 ||
         BV_ArrivalTime(receiver, point, 30) > bv_intercept_time + 0.24))
        receiver = world;
    if (kind != BV_SET || receiver != actor || bv_touch_was_block)
    {
        actor.bv_on_two = 0;
        actor.bv_chase_bump = FALSE;
    }
    if (side == BV_HomeEnd())
    {
        bv_home_receiver = receiver;
        if (point_x * side < 10) bv_home_receiver = world;
    }
    else
    {
        bv_away_receiver = receiver;
        if (point_x * side < 10) bv_away_receiver = world;
    }
    if (actor.bv_dive_until > time || (actor.bv_getup_at && time < actor.bv_getup_at + 0.35)) return;
    if (actor.bv_runout != '0 0 0' &&
        time < actor.bv_last_contact + BV_RunoutDuration(actor)) return;
    // The digger has no time for a full outside approach when the partner
    // is already airborne. Leave a clear landing lane on the inside hip.
    if (actor.bv_getup_at && bv_touch_team == side && bv_touch_actor == actor &&
        bv_touches == 1 && receiver != world && receiver != actor &&
        BV_JumpThreat(receiver) && !bv_touch_was_block)
    {
        actor.bv_scramble_until = time + 0.48;
        actor.bv_covering = TRUE;
        actor.bv_cover_at = time + bv_intercept_time;
        actor.bv_goal = receiver.origin;
        actor.bv_goal_z = 24;
        actor.bv_goal_x = side * (fabs(receiver.origin_x) + 48);
        actor.bv_goal_y = receiver.origin_y - 34;
        if (receiver.origin_y < 0) actor.bv_goal_y = receiver.origin_y + 34;
        actor.v_angle_y = vectoyaw(bv_ball.origin - actor.origin);
        return;
    }
    if (actor.bv_scramble_until > time && bv_touch_team == side && bv_touches == 2 &&
        bv_touch_actor != world && (bv_touch_actor.bv_kind == BV_SPIKE || bv_touch_actor.bv_kind == BV_ROLL))
        return;
    actor.bv_scramble_until = 0;
    // Stay in cover until the hitter lands. Running to base across their
    // landing lane causes repeated hull collisions. A deflection or a new
    // possession always releases the cover on the very next plan.
    if (actor.bv_covering && bv_touch_team == side && bv_touches == 3 &&
        bv_touch_actor != world && !(bv_touch_actor.flags & FL_ONGROUND) &&
        !bv_touch_was_block && time - bv_touch_actor.bv_last_contact < 0.5)
    {
        actor.v_angle_y = vectoyaw(bv_ball.origin - actor.origin);
        return;
    }
    actor.bv_covering = FALSE;
    if (bv_touch_team != side || bv_touches == 3) actor.bv_open_side = 0;
    // Finish the strike facing the court before turning for the return.
    if (!(actor.flags & FL_ONGROUND) && actor.bv_recover_until > time &&
        (actor.bv_kind == BV_SPIKE || actor.bv_kind == BV_ROLL))
    {
        actor.bv_goal = actor.origin + actor.bv_strike_drift * 0.25;
        return;
    }
    if (point_x * side < 10 || receiver != actor)
    {
        actor.bv_preparing = 0;
        actor.bv_armed_until = 0;
        actor.bv_goal = '0 0 24';
        if (receiver != world && receiver == bv_seam_owner && bv_touch_team != side)
        {
            actor.bv_goal_x = side * 78;
            if (time < bv_seam_until) actor.bv_goal_x = side * 170;
            actor.bv_goal_y = point_y + 37;
            if (actor.origin_y < point_y) actor.bv_goal_y = point_y - 37;
        }
        else if (width > 112 && fabs(point_y) > 112 && receiver != world)
        {
            actor.bv_goal_x = side * 88;
            actor.bv_goal_y = BV_Clamp(point_y, -108, 108);
        }
        else if ((bv_touch_team == side && bv_touches == 1) ||
            (bv_touch_team != side && !bv_touches && receiver != world && point_x * side >= 10))
        {
            if (receiver != world && receiver.bv_bump_lane && bv_touch_team == side)
            {
                // Pass behind the runner before closing back toward the net.
                actor.bv_goal_x = side * BV_Clamp(fabs(point_x) + 44, 96, 145);
                actor.bv_goal_y = BV_Clamp(point_y + receiver.bv_bump_lane * 30, -100, 100);
            }
            else if (bv_touch_actor == actor && bv_touch_team == side && !bv_touch_was_block &&
                (actor.bv_open_side || (bv_intercept_time > 0.32 && fabs(point_y) < 94 && point_x * side > 40)))
            {
                // The passer needs an outside path around the setter.
                if (!actor.bv_open_side)
                {
                    actor.bv_open_side = 1;
                    if (actor.origin_y < point_y) actor.bv_open_side = -1;
                }
                actor.bv_goal_x = side * 131;
                actor.bv_goal_y = actor.bv_open_side * 111;
            }
            else
            {
                actor.bv_goal_x = side * 78;
                actor.bv_goal_y = BV_Clamp(point_y * 0.35, -48, 48);
            }
        }
        else if (bv_touch_team == side && bv_touches == 2)
        {
            // Leave the hitter's path open and cover a short block rebound.
            if (point_x * side > 0 && point_x * side <= 105 && BV_BlockThreat(side, point))
            {
                actor.bv_covering = TRUE;
                actor.bv_cover_at = time + bv_intercept_time;
                actor.bv_goal_x = side * (fabs(point_x) + 51);
                actor.bv_goal_y = point_y + 38;
                if (point_y > 0) actor.bv_goal_y = point_y - 38;
                // Let the hitter leave the sand before crossing behind.
                if (receiver != world && (receiver.flags & FL_ONGROUND) &&
                    fabs(receiver.origin_x - actor.origin_x) < 45 &&
                    (actor.origin_y - receiver.origin_y) * (actor.bv_goal_y - receiver.origin_y) < 0)
                {
                    actor.bv_goal_y = point_y + 38;
                    if (actor.origin_y < receiver.origin_y) actor.bv_goal_y = point_y - 38;
                }
            }
            else
            {
                actor.bv_goal_x = side * 124;
                actor.bv_goal_y = 58;
                if (actor == bv_opponent1) actor.bv_goal_y = -58;
            }
        }
        else
        {
            actor.bv_goal_x = side * 78;
            if (actor == bv_opponent2) actor.bv_goal_x = side * 185;
            actor.bv_goal_y = 58;
            if (actor == bv_opponent1) actor.bv_goal_y = -58;
            if (bv_serve_blocker != world && side == bv_serving_team && bv_touches <= 1)
            {
                actor.bv_goal_x = side * 163;
                if (actor == bv_serve_blocker)
                {
                    actor.bv_goal_x = side * 32;
                    actor.bv_goal_y = BV_Clamp(point_y, -68, 68);
                }
            }
            // Recover on the side each player came down on. The fixed
            // shirt order would send both players through each other when
            // the hitter comes across the setter on a back set.
            if (side != BV_HomeEnd() && bv_touch_team == side && bv_touches == 3 &&
                bv_opponent1.origin_y > bv_opponent2.origin_y)
                actor.bv_goal_y = -actor.bv_goal_y;
        }
        // Keep eyes on the ball while moving off-ball so lateral shuffles and
        // backpedals match real FIVB court tracking.
        heading = bv_ball.origin - actor.origin;
        if (actor.bv_covering && receiver != world)
        {
            // Track the ball through release and turn toward the hitter's lane.
            heading = heading + (point - bv_ball.origin) *
                BV_Smooth((time - actor.bv_last_contact - 0.22) / 0.28);
        }
        heading_z = 0;
        if (vlen(heading) > 8)
        {
            actor.v_angle_y = vectoyaw(normalize(heading));
            actor.angles_y = actor.v_angle_y;
        }
        return;
    }
    partner = bv_match_owner;
    if (side != BV_HomeEnd())
    {
        partner = bv_opponent1;
        if (actor == partner) partner = bv_opponent2;
    }
    // Keep the alternate forecast local. The next planner on this team
    // reuses the original point and time, including when a jump is declined.
    arrival = bv_intercept_time;
    if (kind == BV_SET && !bv_touch_was_block && !bv_serve_pending && fabs(point_y) <= 112)
    {
        set_time = bv_intercept_time;
        set_point = point;
        BV_SecondBall(actor, side);
        if (actor.bv_on_two)
        {
            kind = actor.bv_on_two;
            point = bv_intercept;
            arrival = bv_intercept_time;
        }
        bv_intercept = set_point;
        bv_intercept_time = set_time;
    }
    // A short rebound below the setting window still has a second touch.
    // Reforecast at the kneeling platform without disturbing the other bot.
    low_second = FALSE;
    chest = knees = FALSE;
    if (kind == BV_SET && !actor.bv_on_two && !actor.bv_chase_bump && fabs(point_y) <= 112 &&
        (actor.bv_rescue_frame == BV_ANIM_KNEE_SAVE ||
         (point_z < 60 && bv_ball.velocity_z < 0 && point_x * side >= 26)))
    {
        set_point = bv_intercept;
        set_time = bv_intercept_time;
        // A descending short pass within one step can still be taken
        // at chest height. A late arrival must get down to the knee.
        BV_Forecast(51);
        heading = bv_intercept - actor.origin;
        heading_z = 0;
        if (actor.bv_rescue_frame != BV_ANIM_KNEE_SAVE && bv_intercept_z >= 50.9 &&
            (actor.flags & FL_ONGROUND) && vlen(actor.velocity) < 45 &&
            fabs(vlen(heading) - 18) < 6 && !bv_touch_was_block)
            chest = TRUE;
        if (!chest)
        {
            BV_Forecast(37.1);
            heading = bv_intercept - actor.origin;
            heading_z = 0;
            if ((actor.flags & FL_ONGROUND) && bv_intercept_z >= 37 &&
                actor.bv_rescue_frame != BV_ANIM_KNEE_SAVE &&
                (actor.bv_rescue_frame == BV_ANIM_DOUBLE_KNEE ||
                 (vlen(actor.velocity) < 75 && fabs(vlen(heading) - 20) < 5)))
                knees = TRUE;
            else BV_Forecast(29.32);
        }
        if (bv_intercept_x * side >= 22 && fabs(bv_intercept_y) <= 112 &&
            BV_ArrivalTime(actor, bv_intercept, 30) <= bv_intercept_time + 0.10)
        {
            low_second = TRUE;
            kind = BV_PASS;
            point = bv_intercept;
            arrival = bv_intercept_time;
        }
        bv_intercept = set_point;
        bv_intercept_time = set_time;
    }
    // A deflection chased along the tape can be bumped in stride. Keep
    // the lane through the final steps even as the gap closes.
    if (kind != BV_SET || actor.bv_on_two || low_second) actor.bv_bump_lane = 0;
    else if (!actor.bv_bump_lane && !bv_touch_was_block && point_x * side >= 28 &&
             point_x * side < 94 && fabs(point_y) < 108 && fabs(point_y - actor.origin_y) > 46 &&
             fabs(bv_ball.velocity_y) > 45 && (point_y - actor.origin_y) * bv_ball.velocity_y > 0)
    {
        actor.bv_bump_lane = 1;
        if (point_y < actor.origin_y) actor.bv_bump_lane = -1;
    }
    // Commit to a reverse forearm set only for an in-bounds ball
    // running deep behind the setter. Keep the shared forecast intact.
    if (kind != BV_SET || actor.bv_on_two) actor.bv_chase_bump = FALSE;
    else if (point_x * side > 150 && point_x * side < 245 &&
        (point_x - actor.origin_x) * side > 42 && bv_ball.velocity_x * side > 35 &&
        fabs(point_y) <= 108 && !bv_touch_was_block)
        actor.bv_chase_bump = TRUE;
    if (actor.bv_chase_bump || actor.bv_bump_lane)
    {
        set_point = bv_intercept;
        set_time = bv_intercept_time;
        BV_Forecast(38.42);
        point = bv_intercept;
        arrival = bv_intercept_time;
        bv_intercept = set_point;
        bv_intercept_time = set_time;
        kind = BV_PASS;
    }
    heading = normalize(bv_ball.origin - actor.origin);
    heading_z = 0;
    if (vlen(heading) < 0.5) heading = BV_Heading(actor.v_angle_y);
    if (actor.bv_on_two || kind == BV_SPIKE) heading = '-1 0 0' * side;
    else if (width > 112 && fabs(point_y) > 112) heading = point - actor.origin;
    if (actor.bv_chase_bump || actor.bv_bump_lane || low_second) heading = point - actor.origin;
    delay = 0.5;
    if (kind == BV_SET) delay = BV_SetDelay(partner, side, arrival);
    if (kind == BV_SET && !actor.bv_on_two)
    {
        heading = '0 0 0';
        heading_x = side * (56 + 18 * delay) - point_x;
        heading_y = BV_Clamp(partner.origin_y, -80, 80) - point_y;
        if (vlen(heading) < 8) heading = '-1 0 0' * side;
    }
    actor.v_angle_y = vectoyaw(heading);
    actor.angles_y = actor.v_angle_y;
    actor.bv_goal = point - BV_Heading(actor.v_angle_y) * 17;
    if (kind == BV_SET && !actor.bv_on_two)
        actor.bv_goal = point - BV_Heading(actor.v_angle_y) * 8.5;
    if (actor.bv_chase_bump)
        actor.bv_goal = point - BV_Heading(actor.v_angle_y) * 11.75;
    if (low_second)
    {
        actor.bv_goal = point - BV_Heading(actor.v_angle_y) * 28.1;
        if (knees) actor.bv_goal = point - BV_Heading(actor.v_angle_y) * 20.27;
        if (chest) actor.bv_goal = point - BV_Heading(actor.v_angle_y) * 18.21;
    }
    // An attack on two leaves the sand from the setting spot, so the block
    // cannot read it. The hitter drifts under the ball in the air.
    if (kind == BV_SPIKE && (!actor.bv_on_two || !(actor.flags & FL_ONGROUND)))
    {
        // Arrive under the set, with the ball in front of the hitting shoulder.
        actor.bv_goal = point - heading * 2 - BV_StrikeOffset(actor, actor.v_angle_y);
        if (!actor.bv_on_two && (actor.flags & FL_ONGROUND))
        {
            // Leave the last 30 cm for flight. Shorten the airborne
            // approach if already under the set instead of stepping back.
            drift = side * BV_Clamp((actor.origin_x - actor.bv_goal_x) * side, 0, 10);
            actor.bv_goal_x = actor.bv_goal_x + drift;
            actor.bv_goal = actor.bv_goal + BV_ApproachOffset(actor, side);
        }
    }
    actor.bv_goal_x = side * BV_Clamp(fabs(actor.bv_goal_x), 28, 248);
    actor.bv_goal_y = BV_Clamp(actor.bv_goal_y, -width, width);
    actor.bv_goal_z = 24;
    // After a missed block, open toward the dig and make space behind
    // the second ball. Leave time to come forward for the final plant.
    if (actor.bv_on_two == BV_SPIKE && (actor.flags & FL_ONGROUND) &&
        (actor.bv_transition || actor.bv_open_until > time) && arrival > 0.68)
    {
        actor.bv_transition = TRUE;
        actor.bv_early_swing = TRUE;
        actor.bv_goal_x = point_x + side * 43;
        actor.bv_goal_y = BV_Clamp(point_y + BV_HandSign(actor) * side * 10, -108, 108);
        heading = bv_ball.origin - actor.origin;
        heading_x = -side * 30;
        actor.v_angle_y = vectoyaw(heading);
    }
    actor.bv_plan_kind = kind;
    actor.bv_arrival_at = time + arrival;
    target = partner.origin;
    target_z = 69;
    actor.bv_shot_apex = 158;
    if (kind == BV_PASS && bv_touch_team == side && bv_touches == 2)
    {
        target = '0 0 3.4';
        target_x = -side * 145;
        // Give a running free ball time to travel back inside the antenna.
        if (fabs(point_y) > 112) actor.bv_shot_apex = 212;
    }
    if (kind == BV_SET || actor.bv_chase_bump || actor.bv_bump_lane || low_second)
    {
        target_x = side * (56 + 18 * delay);
        target_y = BV_Clamp(partner.origin_y, -80, 80);
        if (actor.bv_bump_lane) target_y = BV_Clamp(point_y + actor.bv_bump_lane * 30, -100, 100);
        target_z = BV_ATTACK_HEIGHT;
        actor.bv_shot_apex = 182 + 40 * delay;
    }
    if (kind == BV_SPIKE)
    {
        target = '0 0 3.4';
        target_x = -side * 190;
        actor.bv_shot_apex = BV_Clamp(bv_ball.origin_z + 15, 125, 180);
    }
    actor.bv_shot_target = target;
    if (!actor.bv_preparing && time >= actor.bv_recover_until)
    {
        BV_BeginPreparation(actor, 1);
    }
    actor.bv_action = 1;
    if (kind == BV_SET) actor.bv_action = 2;
    actor.bv_aim = normalize(target - actor.origin);
    actor.bv_aim_z = 0;
    if (low_second && knees) actor.bv_rescue_frame = BV_ANIM_DOUBLE_KNEE;
    else if (low_second && chest) actor.bv_rescue_frame = BV_ANIM_CHEST_BUMP;
    else if (low_second)
    {
        actor.bv_rescue_frame = BV_ANIM_KNEE_SAVE;
        // Move the planted knee under a short second ball. Keep running
        // if the setter is still too far away to get down in time.
        if (!actor.bv_scoot && arrival <= 0.42 && arrival > 0.12 &&
            vlen(actor.bv_goal - actor.origin) < 36)
        {
            actor.bv_scoot = BV_ANIM_SCOOT_R;
            if ((point - actor.origin) * BV_Heading(actor.bv_body_yaw + 90) > 0)
                actor.bv_scoot = BV_ANIM_SCOOT_L;
        }
    }
    else if (actor.bv_chase_bump)
        actor.bv_rescue_frame = BV_ANIM_CHASE_BUMP;
    else if (actor.bv_bump_lane) actor.bv_rescue_frame = 0;
    else if (kind == BV_PASS && BV_TryBotDive(actor, side)) return;
    if (kind == BV_PASS && width > 112 && fabs(point_y) > 112)
    {
        // Aim the reaching arm at the shank.
        // Keep a step beyond impact so there is still momentum to brake.
        if (!actor.bv_rescue_frame)
            actor.bv_rescue_frame = BV_ChaseFrame(bv_touches, (point_y * side > 0) == (bv_touches == 1));
        // Intercept at the overhead palm if there is time to reach it.
        // A short or late chase retains the lower, longer one-arm scoop.
        if (bv_touches == 1 && !BV_HighSave(actor) && bv_ball.origin_z > 78)
        {
            set_point = bv_intercept;
            BV_Forecast(67.89);
            if (fabs(bv_intercept_y) > 128 && fabs(bv_intercept_y) < width &&
                bv_intercept_x * side >= 28 && bv_intercept_time > 0.15 &&
                BV_ArrivalTime(actor, bv_intercept, 22) + 0.025 < bv_intercept_time)
            {
                if (actor.bv_rescue_frame == BV_ANIM_SAVE_L) actor.bv_rescue_frame = BV_ANIM_HIGH_SAVE_L;
                else actor.bv_rescue_frame = BV_ANIM_HIGH_SAVE_R;
            }
            bv_intercept = set_point;
            bv_intercept_time = arrival;
        }
        if (BV_HighSave(actor) && bv_ball.origin_z < 64 && bv_ball.velocity_z < 0)
            actor.bv_rescue_frame = BV_ChaseFrame(1, actor.bv_rescue_frame == BV_ANIM_HIGH_SAVE_L);
        target = BV_ReboundPoint(actor.bv_rescue_frame, FALSE);
        set_point = bv_intercept;
        BV_Forecast(24 + target_z);
        point = bv_intercept;
        actor.bv_arrival_at = time + bv_intercept_time;
        bv_intercept = set_point;
        bv_intercept_time = arrival;
        target_z = 0;
        heading = point - actor.origin;
        heading_z = 0;
        heading = normalize(heading);
        actor.v_angle_y = vectoyaw(heading) - vectoyaw(target);
        if (actor.v_angle_y < 0) actor.v_angle_y = actor.v_angle_y + 360;
        actor.bv_goal = point - heading * (vlen(target) - 12);
        actor.bv_goal_z = 24;
        actor.bv_goal_x = side * BV_Clamp(actor.bv_goal_x * side, 28, 248);
        actor.bv_goal_y = BV_Clamp(actor.bv_goal_y, -width, width);
    }
    else if (!actor.bv_chase_bump && !low_second) actor.bv_rescue_frame = 0;
    if ((kind == BV_SPIKE || actor.bv_on_two) && BV_ApproachWait(arrival) < 0 &&
        arrival > 0.12 && (actor.flags & FL_ONGROUND) &&
        time >= actor.bv_jump_ready && vlen(actor.bv_goal - actor.origin) < 45)
    {
        actor.bv_goal_x = actor.bv_goal_x - drift;
        actor.velocity_z = BV_JumpSpeed();
        actor.flags = actor.flags - (actor.flags & FL_ONGROUND);
        actor.bv_jump_ready = time + 1;
    }
};

// Take shorter steps into the plant. Limit the change in the whole velocity
// vector so a new assignment cannot reverse a sprint in one server frame.
const float BV_SAND_ACCEL = 1650;
vector(entity actor, vector delta, float distance, float speed) BV_SandStride =
{
    local vector current, change, desired;
    local float limit, brake, age;
    current = actor.velocity;
    current_z = 0;
    limit = BV_SAND_ACCEL * frametime;
    // Decelerate a hard reversal on the covering hip. This is off-ball
    // movement and never arms a pass or consumes the dive cooldown.
    if (actor.bv_brake_at && (actor.bv_preparing || actor.bv_blocking ||
        actor.bv_defense_role != 2 || time - actor.bv_brake_at >= 0.52))
        actor.bv_brake_at = 0;
    if (!actor.bv_brake_at && actor.bv_defense_role == 2 && !actor.bv_preparing &&
        !actor.bv_blocking && actor.bv_recover_until <= time && distance > 36 &&
        bv_ball.origin_x * BV_Team(actor) < -6 && vlen(current) > 120 &&
        current * normalize(delta) < -95 && fabs(current_y) > 95)
    {
        actor.bv_brake_at = time;
        actor.bv_brake_side = 1;
        if (current * BV_Heading(actor.bv_body_yaw + 90) < 0) actor.bv_brake_side = -1;
        BV_KickSand(actor.origin, current, 80);
    }
    if (actor.bv_brake_at)
    {
        age = time - actor.bv_brake_at;
        if (age < 0.22) return current * BV_Clamp(1 - frametime / (0.22 - age), 0, 1);
        speed = speed * BV_Smooth((age - 0.36) / 0.16);
    }
    // Leave the feet under the finish before pushing off for the next touch.
    age = time - actor.bv_last_contact;
    if (actor.bv_recover_until > time)
    {
        if (actor.bv_kind == BV_PASS || actor.bv_kind == BV_SET)
            speed = speed * BV_Smooth((age - 0.10) / 0.18);
        if (actor.bv_kind == BV_SERVE)
            speed = speed * BV_Smooth((age - 0.22) / 0.23);
    }
    // Hold the release, then take the first cover step as the hands fold.
    if (actor.bv_kind == BV_SET && actor.bv_covering && age >= 0 && !actor.bv_preparing)
        speed = speed * BV_Smooth((age - 0.24) / 0.20);
    // Keep the bracing hand planted until the leg can push. A new
    // assignment or a short set must still be playable immediately.
    if (actor.bv_kind == BV_PASS && actor.bv_finish_started && !actor.bv_preparing &&
        actor.bv_dive_until <= time && age >= 0 && age < 0.70)
    {
        if (actor.bv_rescue_frame == BV_ANIM_DIG && actor.bv_recoil > 0.25)
        {
            if (age < 0.20) return current * BV_Clamp(1 - frametime / (0.20 - age), 0, 1);
            speed = speed * BV_Smooth((age - 0.41) / 0.20);
        }
        else if (actor.bv_rescue_frame == BV_ANIM_CHASE_BUMP)
            speed = speed * BV_Smooth((age - 0.28) / 0.20);
        else if (actor.bv_rescue_frame == BV_ANIM_DOUBLE_KNEE)
            speed = speed * BV_Smooth((age - 0.44) / 0.2);
        else if (actor.bv_rescue_frame == BV_ANIM_KNEE_SAVE)
            speed = speed * BV_Smooth((age - 0.32) / 0.20);
        else if (actor.bv_pass_lane == BV_LANE_LOW && !actor.bv_rescue_frame)
        {
            if (actor.bv_knee_pop) speed = speed * BV_Smooth((age - 0.24) / 0.16);
            else speed = speed * BV_Smooth((age - 0.44) / 0.20);
        }
    }
    // The recovery clock starts at impact, the plant starts at touchdown.
    if (actor.bv_kind == BV_SPIKE && !actor.bv_preparing &&
        actor.bv_last_contact >= actor.bv_anim_air_started)
    {
        if (actor.bv_fall && (!actor.bv_anim_air || (actor.flags & FL_ONGROUND)))
        {
            if (actor.bv_anim_air) return actor.bv_strike_drift;
            if (time < actor.bv_anim_started + 0.84)
                return actor.bv_strike_drift * (1 - BV_Smooth((time - actor.bv_anim_started) / 0.28));
        }
        if (actor.bv_anim_air) return '0 0 0';
        if (actor.bv_anim_started >= actor.bv_last_contact &&
            time - actor.bv_anim_started < 0.2 + 0.48 * (actor.bv_brace_side != 0))
            return '0 0 0';
    }
    desired = '0 0 0';
    // The goal includes twelve units of runout. Time the hand to the
    // middle of the server step that contains the predicted touch.
    if (actor.bv_preparing && actor.bv_rescue_frame && actor.bv_rescue_frame != BV_ANIM_KNEE_SAVE && actor.bv_arrival_at > time)
        speed = BV_Clamp((distance - 12) / (actor.bv_arrival_at - time + 0.5 * frametime), 0, speed);
    if (actor.bv_preparing && actor.bv_scoot && actor.bv_rescue_frame == BV_ANIM_KNEE_SAVE)
        speed = BV_Clamp(distance / BV_Clamp(actor.bv_arrival_at - time - 0.08, 0.04, 0.4), 0, speed);
    if (distance > 2)
    {
        // Leave half a step for discrete movement at server cadence. Aim
        // just inside the two-unit tolerance so a small correction settles.
        brake = sqrt(2 * BV_SAND_ACCEL * (distance - 1) + 0.25 * limit * limit) - 0.5 * limit;
        desired = normalize(delta) * BV_Clamp(brake, 0, speed);
    }
    if (age >= 0 && actor.bv_runout != '0 0 0')
    {
        if (BV_ThirdRunout(actor) && age < 0.48)
        {
            desired = actor.bv_runout * (1 - BV_Smooth((age - 0.09) / 0.39));
            if (fabs(actor.origin_y) >= 204 && desired_y * actor.origin_y > 0) desired_y = 0;
        }
        else if (BV_HighSave(actor) && age < 0.42)
        {
            desired = actor.bv_runout * (1 - BV_Smooth((age - 0.15) / 0.27));
            if (fabs(actor.origin_y) >= 204 && desired_y * actor.origin_y > 0) desired_y = 0;
        }
        else if (age < 0.25) desired = actor.bv_runout * (1 - BV_Smooth((age - 0.04) / 0.21));
    }
    if (actor.bv_bump_slide && age >= 0 && age < 0.56 && !actor.bv_preparing)
        return actor.bv_slide_velocity * (1 - BV_Smooth(age / 0.48));
    if (age >= 0 && age < 0.32 && actor.bv_running_bump && !actor.bv_preparing)
        desired = actor.bv_slide_velocity * (1 - BV_Smooth(age / 0.32));
    if (actor.bv_wide_receive && age >= 0 && age < 0.44 && !actor.bv_preparing)
        return '0 0 0';
    change = desired - current;
    if (vlen(change) > limit) return current + normalize(change) * limit;
    return desired;
};

void(entity actor) BV_MoveBot =
{
    local entity saved;
    local vector delta, before;
    local float distance, speed, step, turn;
    BV_FinishBotDive(actor);
    delta = actor.bv_goal - actor.origin;
    delta_z = 0;
    distance = vlen(delta);
    speed = BV_Clamp(autocvar_bv_bot_speed, 80, 220);
    if (actor.bv_recover_until > time) speed = speed * 0.65;
    if (actor.bv_signal_until > time && !actor.bv_preparing && !actor.bv_blocking) speed = 0;
    if (actor.bv_getup_at && time > actor.bv_getup_at + 0.7) actor.bv_getup_at = 0;
    if (actor.bv_getup_at && actor.bv_scramble_until > time)
        speed = speed * BV_Smooth((time - actor.bv_getup_at - 0.32) / 0.16);
    else if (actor.bv_getup_at)
        speed = speed * BV_Smooth((time - actor.bv_getup_at - 0.26) / 0.41);
    if (actor.bv_block_started && actor.bv_blocking) speed = 0;
    if (actor.bv_replant_at) speed = speed * BV_Smooth((time - actor.bv_replant_at) / 0.12);
    if (actor.bv_dive_until > time)
    {
        /* Commit to the chosen direction, braking at the original goal.
         * Airborne movement still uses the engine's ordinary collision hull.
         */
        delta = actor.bv_dive_direction;
        distance = BV_Clamp((actor.bv_goal - actor.origin) * delta, 0, 256);
        speed = BV_Clamp(distance / BV_Clamp(frametime, 0.001, 0.25), 0, 250);
        if (actor.bv_slide_side) speed = speed * BV_Clamp((actor.bv_dive_until - time) / 0.15, 0, 1);
        if (actor.bv_skid_at)
        {
            speed = vlen(actor.bv_slide_velocity) * (1 - BV_Smooth((time - actor.bv_skid_at) / 0.32));
            distance = speed * frametime + 2;
        }
        delta = delta * speed;
    }
    before = actor.origin;
    actor.gravity = BV_Clamp(autocvar_bv_gravity, 100, 800) /
        BV_Clamp(cvar("sv_gravity"), 1, 2000);
    if (actor.flags & FL_ONGROUND)
    {
        if (actor.bv_dive_until <= time && !actor.bv_getup_at)
        {
            delta = BV_SandStride(actor, delta, distance, speed);
            step = vlen(delta) * frametime;
        }
        else if (distance > 2) step = BV_Clamp(distance, 0, speed * frametime);
        else step = 0;
        if (step > 0)
        {
            saved = self;
            self = actor;
            // Brush past a teammate instead of sticking to them.
            if (!walkmove(vectoyaw(delta), step) && vlen(delta) > 0)
            {
                step = step / vlen(delta);
                if (!walkmove(vectoyaw('1 0 0' * delta_x), fabs(delta_x) * step))
                    walkmove(vectoyaw('0 1 0' * delta_y), fabs(delta_y) * step);
            }
            self = saved;
        }
        actor.velocity = (actor.origin - before) * (1 / BV_Clamp(frametime, 0.001, 0.25));
    }
    else
    {
        if (actor.bv_dive_until <= time)
        {
            step = distance * 4;
            if (actor.bv_plan_kind == BV_SPIKE && actor.bv_preparing)
                step = distance / BV_Clamp(actor.bv_arrival_at - time, 0.05, 1);
            delta = normalize(delta) * BV_Clamp(step, 0, speed);
        }
        if ((actor.bv_kind == BV_SPIKE || (actor.bv_kind == BV_SET && actor.bv_set_drift)) &&
            !actor.bv_preparing && actor.bv_last_contact >= actor.bv_anim_air_started && actor.bv_dive_until <= time)
        {
            delta = actor.bv_strike_drift;
            // Do not coast through the tape or past the playable apron.
            if (fabs(actor.origin_x) <= 23 && delta_x * actor.origin_x < 0) delta_x = 0;
            if (fabs(actor.origin_y) >= 204 && delta_y * actor.origin_y > 0) delta_y = 0;
        }
        actor.velocity_x = delta_x;
        actor.velocity_y = delta_y;
    }
    BV_UpdateFooting(actor);
    // Eyes and aim can track the ball instantly. Body rotation is bounded
    // even at the handoff from attack to defense.
    turn = BV_AngleDelta(actor.v_angle_y, actor.bv_body_yaw);
    // After a deflection, open toward the chase before the outside foot
    // plants. Turning the render yaw never moves a live blocking surface.
    if (actor.bv_block_started && actor.velocity_z < 0 && bv_ball_state == BV_LIVE &&
        !actor.bv_blocking && fabs(delta_y) > 28 && bv_ball.origin_x * BV_Team(actor) > 0)
    {
        actor.bv_pursuit_until = time + 0.38;
        turn = BV_AngleDelta(vectoyaw(delta), actor.bv_body_yaw);
    }
    if (actor.bv_runout != '0 0 0' && time < actor.bv_last_contact + 0.18 + 0.10 * BV_HighSave(actor) + 0.15 * BV_ThirdRunout(actor)) turn = 0;
    if (actor.bv_kind == BV_SPIKE && !actor.bv_preparing &&
        actor.bv_last_contact >= actor.bv_anim_air_started &&
        (actor.bv_anim_air || time - actor.bv_anim_started < 0.2)) turn = 0;
    if (fabs(turn) > 0.5 && actor.bv_dive_until <= time) turn = turn * BV_Clamp(20 * frametime, 0, 1);
    actor.bv_body_yaw = actor.bv_body_yaw + BV_Clamp(turn,
        -480 * frametime, 480 * frametime);
    actor.angles_y = actor.bv_body_yaw;
    actor.bv_charge = BV_Charge(actor);
    BV_Animate(actor);
};

void(entity player, float start, float count, float phase, float looping) BV_Animation;
float(entity actor) BV_ReadyToReact =
{
    return (actor.flags & FL_ONGROUND) && !actor.bv_anim_air &&
        (!actor.bv_getup_at || time >= actor.bv_getup_at + 0.67) &&
        time >= actor.bv_anim_started + 0.3 && time >= actor.bv_recover_until &&
        (!actor.bv_dive_until || time >= actor.bv_dive_until + 0.67);
};

// The helper or the celebrating teammate walks up to palm distance.
void(entity actor, float distance, float speed) BV_StepToPartner =
{
    local vector before;
    local entity saved;
    saved = self;
    self = actor;
    before = actor.origin;
    walkmove(actor.angles_y, BV_Clamp(distance - 39, 0, speed * frametime));
    self = saved;
    actor.velocity = (actor.origin - before) * (1 / BV_Clamp(frametime, 0.001, 0.25));
    BV_Animate(actor);
};

// Walk rather than snapping the partners to their contact marks.
void(entity actor, float distance, float target, float speed) BV_PairStride =
{
    local entity saved;
    local vector before;
    local float step;
    step = BV_Clamp(distance - target, -speed * frametime, speed * frametime);
    if (fabs(step) < 0.01) return;
    saved = self;
    self = actor;
    before = actor.origin;
    walkmove(actor.angles_y, step);
    self = saved;
    actor.velocity = (actor.origin - before) * (1 / BV_Clamp(frametime, 0.001, 0.25));
};

// Only the two computer teammates can walk into a paired gesture. The
// human's partner can turn to acknowledge them without steering the camera.
void(entity actor, entity mate) BV_PauseBot =
{
    local vector delta;
    local float age, distance, phase;
    actor.bv_preparing = 0;
    actor.bv_armed_until = 0;
    actor.velocity_x = 0;
    actor.velocity_y = 0;
    if (actor.flags & FL_ONGROUND) actor.bv_blocking = FALSE;
    age = time + 2 - bv_match_next;
    // Meet a teammate who is still low after a last-ditch dig. Do not
    // replace the airborne save or move the human into a paired gesture.
    if (bv_check_on != world && (actor == bv_check_on || mate == bv_check_on) &&
        age >= 0.5 && age < 1.75 && (actor.flags & FL_ONGROUND) && (mate.flags & FL_ONGROUND))
    {
        delta = mate.origin - actor.origin;
        delta_z = 0;
        actor.angles_y = actor.v_angle_y = vectoyaw(delta);
        distance = vlen(delta);
        if (distance > 40 && actor != bv_check_on)
        {
            BV_StepToPartner(actor, distance, 70);
            return;
        }
        phase = (age >= 1.12 && age < 1.46 && distance <= 40);
        // Both hands must start the tap on the same tick, regardless of
        // when the last walking step or the get-up blend began.
        if (actor == bv_check_on)
        {
            if (actor.frame != BV_ANIM_KNEEL + phase) actor.bv_anim_next = 0;
            BV_Animation(actor, BV_ANIM_KNEEL, BV_ANIM_KNEEL_COUNT, phase, FALSE);
        }
        else
        {
            if (actor.frame != BV_ANIM_ASSIST + phase) actor.bv_anim_next = 0;
            BV_Animation(actor, BV_ANIM_ASSIST, BV_ANIM_ASSIST_COUNT, phase, FALSE);
        }
        return;
    }
    if (age < 0.22 || age >= 1.95 || !BV_ReadyToReact(actor))
    {
        BV_Animate(actor);
        return;
    }
    delta = mate.origin - actor.origin;
    delta_z = 0;
    distance = vlen(delta);
    actor.angles_y = actor.v_angle_y = vectoyaw(delta);
    // Let a winning blocker land, squeeze both fists, then join the
    // teammate. Hold both halves of the paired gesture on the same clock.
    if (bv_touch_was_block && bv_touch_team == bv_serving_team &&
        (actor == bv_touch_actor || mate == bv_touch_actor) && age < 0.94)
    {
        if (actor == bv_touch_actor)
            BV_Animation(actor, BV_ANIM_BLOCK_WIN, BV_ANIM_BLOCK_WIN_COUNT, (age - 0.40) / 0.42, FALSE);
        else if (distance > 46) BV_StepToPartner(actor, distance, 65);
        else BV_Animation(actor, BV_ANIM_ACK, BV_ANIM_ACK_COUNT, age, FALSE);
        return;
    }
    phase = (age - 0.85) / 0.65;
    if (mate.bv_isbot && BV_ReadyToReact(mate) && bv_check_on == world &&
        (bv_slap_at || (age < 1.2 && distance <= 104 &&
        (BV_Team(actor) == bv_serving_team || (distance <= 74 && age >= 0.45)))))
    {
        if (distance > 46 && !bv_slap_at)
        {
            BV_StepToPartner(actor, distance, 65);
            return;
        }
        if (!bv_slap_at) bv_slap_at = time;
        phase = time - bv_slap_at;
        // Keep walking into palm range, then close the final unit on a win.
        // Both bots run the same clock even if one arrived a step earlier.
        if (phase < 0.52)
        {
            BV_PairStride(actor, distance, 39, 24);
            // The last walking step can leave the clients one tick apart.
            // Give both the same palm target through the contact blend.
            if (phase >= 0.20 && phase < 0.35 && fabs(distance - 39) < 1)
            {
                phase = 0.24;
                if (actor.frame != BV_ANIM_SLAP_UP + 3 && actor.frame != BV_ANIM_SLAP_DOWN + 3)
                    actor.bv_anim_next = 0;
            }
            if (actor == bv_opponent1)
                BV_Animation(actor, BV_ANIM_SLAP_UP, BV_ANIM_SLAP_UP_COUNT, phase / 0.48, FALSE);
            else BV_Animation(actor, BV_ANIM_SLAP_DOWN, BV_ANIM_SLAP_DOWN_COUNT, phase / 0.48, FALSE);
        }
        else if (phase < 0.90 && BV_Team(actor) == bv_serving_team)
        {
            BV_PairStride(actor, distance, 38, 16);
            BV_Animation(actor, BV_ANIM_SHOULDER_TAP, BV_ANIM_SHOULDER_TAP_COUNT,
                (phase - 0.46) / 0.32, FALSE);
        }
        else
        {
            BV_PairStride(actor, distance, 64, 46);
            BV_Animate(actor);
        }
        return;
    }
    if (BV_Team(actor) != bv_serving_team)
    {
        BV_Animation(actor, BV_ANIM_ACK, BV_ANIM_ACK_COUNT, phase, FALSE);
        return;
    }
    BV_Animation(actor, BV_ANIM_PUMP, BV_ANIM_PUMP_COUNT, phase, FALSE);
};

// Carry the toss forward with the approach. Only bots supply automatic
// movement. The player can run into their own toss with ordinary input.
void(entity actor) BV_ServeApproach =
{
    local entity saved;
    local float step, speed;
    // The long step takes most of the ground travel. Brake into the short
    // close so the toss stays in front of the striking shoulder.
    speed = BV_HOP_RUN;
    if (actor.bv_serve_style != BV_JUMP_FLOAT)
    {
        step = (time - actor.bv_prepare_started) /
            (BV_ServeTime(actor) - BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800));
        step = 0.62 + 0.56 * BV_Smooth((step - 0.40) / 0.35) - 0.72 * BV_Smooth((step - 0.80) / 0.20);
        speed = BV_SERVE_RUN * step;
    }
    step = BV_Clamp(fabs(actor.origin_x) - BV_HALF_LENGTH - 18, 0, speed * frametime);
    if (step > 0)
    {
        saved = self;
        self = actor;
        walkmove(actor.v_angle_y, step);
        self = saved;
    }
};

void() BV_UpdateBots =
{
    if (bv_match_phase >= BV_MATCH_POINT)
    {
        BV_PauseBot(bv_partner, bv_match_owner);
        BV_PauseBot(bv_opponent1, bv_opponent2);
        BV_PauseBot(bv_opponent2, bv_opponent1);
        return;
    }
    if (bv_match_phase == BV_MATCH_SERVE)
    {
        if (bv_server.bv_isbot && bv_ball_state == BV_HELD && time >= bv_server.bv_plan_next)
        {
            BV_BeginPreparation(bv_server, 1);
        }
        if (bv_server.bv_isbot && bv_server.bv_serve_contact &&
            (bv_server.bv_serve_style == BV_TOPSPIN_SERVE || bv_server.bv_serve_style == BV_JUMP_FLOAT) && (bv_server.flags & FL_ONGROUND))
            BV_ServeApproach(bv_server);
        if (bv_server.bv_isbot && bv_server.bv_serve_style == BV_JUMP_FLOAT && bv_server.bv_serve_contact &&
            (bv_server.flags & FL_ONGROUND) && time >= bv_server.bv_jump_ready &&
            time - bv_server.bv_prepare_started >= BV_ServeTime(bv_server) - BV_HopFlight())
        {
            bv_server.velocity = BV_Heading(bv_server.v_angle_y) * BV_HOP_RUN;
            bv_server.velocity_z = 2 * BV_HOP_HEIGHT / BV_HopFlight();
            bv_server.flags = bv_server.flags - (bv_server.flags & FL_ONGROUND);
            bv_server.bv_jump_ready = time + 1;
        }
        // Let the server close before takeoff, allowing for practice gravity.
        if (bv_server.bv_isbot && bv_server.bv_serve_contact &&
            bv_server.bv_serve_style == BV_TOPSPIN_SERVE &&
            (bv_server.flags & FL_ONGROUND) && time >= bv_server.bv_jump_ready &&
            time - bv_server.bv_prepare_started >=
            BV_ServeTime(bv_server) - BV_JumpSpeed() / BV_Clamp(autocvar_bv_gravity, 100, 800))
        {
            bv_server.velocity = BV_Heading(bv_server.v_angle_y) * BV_SERVE_RUN;
            bv_server.velocity_z = BV_JumpSpeed();
            bv_server.flags = bv_server.flags - (bv_server.flags & FL_ONGROUND);
            bv_server.bv_jump_ready = time + 1;
        }
        BV_Animate(bv_partner);
        BV_Animate(bv_opponent1);
        BV_Animate(bv_opponent2);
        return;
    }
    if (time >= bv_bot_plan_at)
    {
        bv_bot_plan_at = time + 0.08;
        BV_PlanBot(bv_partner, BV_HomeEnd(), TRUE);
        BV_PlanBot(bv_opponent1, -BV_HomeEnd(), TRUE);
        BV_PlanBot(bv_opponent2, -BV_HomeEnd(), FALSE);
        BV_PlanDefense(-1);
        BV_PlanDefense(1);
    }
    bv_match_owner.bv_match_hint = BV_HINT_COVER;
    if (bv_home_receiver == bv_match_owner)
    {
        bv_match_owner.bv_match_hint = BV_HINT_RECEIVE;
        if (bv_touch_team == BV_HomeEnd() && bv_touches == 1) bv_match_owner.bv_match_hint = BV_HINT_SET;
        if (bv_touch_team == BV_HomeEnd() && bv_touches == 2) bv_match_owner.bv_match_hint = BV_HINT_ATTACK;
    }
    if (bv_match_owner.bv_defense_role == 1) bv_match_owner.bv_match_hint = BV_HINT_BLOCK;
    BV_MoveBot(bv_partner);
    BV_MoveBot(bv_opponent1);
    BV_MoveBot(bv_opponent2);
};
