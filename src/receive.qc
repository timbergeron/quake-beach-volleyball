// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* Receive skill comes from a physical rebound: read the approach, aim the
 * platform, plant, cushion the speed and release as the ball reaches it.
 */
float(entity player) BV_IsReceiving =
{
    if (player.bv_serve_contact) return FALSE;
    if (player.bv_receive_contact) return TRUE;
    if (bv_ball_state != BV_LIVE) return FALSE;
    if (bv_match)
        return bv_match_phase == BV_MATCH_RALLY && bv_touch_team != BV_Team(player);
    return player.bv_mode == 1 && bv_feeder == player && bv_last_player != player;
};

float(entity player) BV_HardDrive =
{
    return BV_IsReceiving(player) && vlen(bv_ball.velocity) > 360 &&
        bv_last_player != world && bv_last_player.bv_kind == BV_SPIKE;
};

float(entity player) BV_ReceiveError =
{
    local vector relative_position, relative_velocity;
    local float speed_squared;
    BV_ContactZone(player, bv_ball.origin);
    relative_position = bv_ball.origin - bv_hand_position;
    relative_velocity = bv_ball.velocity - player.velocity;
    speed_squared = relative_velocity * relative_velocity;
    if (speed_squared < 1) return 0;
    return -(relative_position * relative_velocity) / speed_squared;
};

float(entity player) BV_ReceiveTiming =
{
    local float timing;
    if (player.bv_receive_committed) return player.bv_release_timing;
    timing = 1 - BV_Smooth((fabs(BV_ReceiveError(player)) - 0.035) / 0.12);
    if (!player.bv_isbot && player.bv_assisted && player.bv_preparing)
        timing = BV_Clamp(timing, 0, 0.6);
    return timing;
};

/* Anticipate the ordinary falling approach from the trajectory being read.
 * Float wake is deliberately omitted: late drift must still be handled by
 * movement and a fresh platform read through Shift, rather than auto aim.
 */
vector(entity player) BV_ReadIncoming =
{
    local vector position, flight_velocity, spin;
    local float age, height;
    position = bv_ball.origin;
    flight_velocity = bv_ball.velocity;
    spin = bv_ball_spin;
    height = player.origin_z + 20;
    if (player.bv_action == 2) height = player.origin_z + 45;
    age = 0;
    while (age < 3 && !(flight_velocity_z < 0 && position_z <= height))
    {
        BV_Integrate(position, flight_velocity, spin, BV_STEP * 2);
        position = bv_step_position;
        flight_velocity = bv_step_velocity;
        spin = bv_step_spin;
        age = age + BV_STEP * 2;
    }
    return normalize(flight_velocity);
};

/* Presentation only: which side of the body the ball will reach, and how soon.
 * The platform is offered where the ball arrives, late, as passers do. Reach,
 * timing and the rebound never read this lane.
 */
const float BV_LANE_FRONT = 0;
const float BV_LANE_LEFT = 1;
const float BV_LANE_RIGHT = 2;
const float BV_LANE_LOW = 3;
const float BV_LANE_BUMP = 4;     // Forearm set: the platform carries on overhead.
const float BV_LANE_BACK = 5;     // Hand set released behind the setter.
const float BV_LANE_JUMP = 6;     // Set in the air, including its landing.
float(entity player) BV_ReadPlatform =
{
    local vector hand, relative, incoming, heading, left, arrival;
    local float radius, gravity, height, fall, closest, sideways, forward, wide;
    if (bv_ball_state != BV_LIVE) return 10;
    // The contact zone is shared output; a visual read must not disturb it.
    hand = bv_hand_position;
    radius = bv_hand_radius;
    BV_ContactZone(player, bv_ball.origin);
    relative = bv_ball.origin - bv_hand_position;
    closest = BV_ReceiveError(player);
    gravity = BV_Clamp(autocvar_bv_gravity, 100, 800);
    incoming = bv_ball.velocity - player.velocity;
    // Default to the falling ball reaching hand height...
    height = incoming_z * incoming_z + 2 * gravity * relative_z;
    fall = 0;
    if (height > 0) fall = BV_Clamp((incoming_z + sqrt(height)) / gravity, 0, 10);
    arrival = relative + incoming * fall - '0 0 0.5' * (gravity * fall * fall);
    // ...but a driven ball meets the arms first, wherever it passes nearest.
    if (closest > 0 && closest < 0.6)
    {
        heading = relative + incoming * closest - '0 0 0.5' * (gravity * closest * closest);
        if (vlen(heading) < bv_hand_radius)
        {
            fall = closest;
            arrival = heading;
        }
    }
    bv_hand_position = hand;
    bv_hand_radius = radius;
    // Leave a ball that lands well outside reach to footwork, or a partner.
    if (vlen(arrival) > 45)
    {
        player.bv_pass_lane = BV_LANE_FRONT;
        return 10;
    }
    heading = BV_Heading(player.v_angle_y);
    left = '0 0 0';
    left_x = -heading_y;
    left_y = heading_x;
    sideways = arrival * left;
    forward = arrival * heading;
    // A chosen side is kept through small drift, so the arms do not flicker.
    wide = 7;
    if (player.bv_pass_lane == BV_LANE_LEFT || player.bv_pass_lane == BV_LANE_RIGHT) wide = 4;
    if (player.bv_action == 2)
    {
        // Setters get under the ball. Only a long reach, or feet still running at
        // the touch, needs the split step; once taken, the step is kept.
        player.bv_pass_lane = BV_LANE_FRONT;
        incoming = player.velocity;
        incoming_z = 0;
        if (player.bv_anim_clip == BV_ANIM_SET_TOUCH_SPLIT || arrival_z < -14 || forward > 20 ||
            (fall < 0.12 && vlen(incoming) > 60)) player.bv_pass_lane = BV_LANE_LOW;
        return fall;
    }
    player.bv_pass_lane = BV_LANE_FRONT;
    if (BV_HardDrive(player) || (player == bv_seam_owner && player.bv_low_until > time))
        player.bv_pass_lane = BV_LANE_LOW;
    else if (sideways > wide) player.bv_pass_lane = BV_LANE_LEFT;
    else if (sideways < -wide) player.bv_pass_lane = BV_LANE_RIGHT;
    else if (arrival_z < -8 || forward > 12) player.bv_pass_lane = BV_LANE_LOW;
    return fall;
};

/* Seconds until a jump would put the attacker at the peak as the ball drops to
 * attack height. Presentation only; -10 means there is no ball to time.
 */
float() BV_TakeoffTime =
{
    local float gravity, height;
    if (bv_ball_state != BV_LIVE) return -10;
    gravity = BV_Clamp(autocvar_bv_gravity, 100, 800);
    height = bv_ball.velocity_z * bv_ball.velocity_z + 2 * gravity * (bv_ball.origin_z - BV_ATTACK_HEIGHT);
    if (height < 0) return -10;
    return (bv_ball.velocity_z + sqrt(height) - BV_JumpSpeed()) / gravity - 0.04;
};

/* Seconds until an airborne attacker's hand meets the ball. Both are falling
 * freely, so they close at a steady rate. Returns 10 without a hit to swing at.
 */
float(entity player) BV_SwingTime =
{
    local vector relative, closing;
    local float arrival;
    if (bv_ball_state != BV_LIVE || !(player.bv_armed_until > time || player.bv_preparing)) return 10;
    relative = bv_ball.origin - player.origin;
    closing = bv_ball.velocity - player.velocity;
    if (closing_z > -20) return 10;
    if (BV_IsJumpAttack(player))
        arrival = (BV_PALM_HEIGHT + BV_TIP_HEIGHT + BV_TIP_RADIUS + BV_RADIUS - relative_z) / closing_z;
    else arrival = (66 - relative_z) / closing_z;
    relative = relative + closing * arrival - BV_Heading(player.v_angle_y) * BV_STRIKE_REACH;
    relative_z = 0;
    if (arrival < -0.25 || vlen(relative) > 34) return 10;
    // Lead only the last hand blend on a manual jump attack. Release
    // still owns the actual hit. Keep the bow while waiting for a high set.
    if (player.bv_armed_until <= time && !player.bv_assisted &&
        (!BV_IsJumpAttack(player) || arrival > 0.08 || arrival < 0)) return 10;
    return arrival;
};

void(entity player, vector contact) BV_BuildReceive =
{
    local vector heading, desired, read, normal, incoming, horizontal;
    local float angle, cushion, speed;
    horizontal = player.velocity;
    horizontal_z = 0;
    incoming = bv_ball.velocity - horizontal;
    heading = player.bv_aim;
    if (vlen(heading) < 0.5) heading = BV_Heading(player.v_angle_y);
    angle = (50 + player.bv_arc * 25 + BV_Clamp(-player.bv_last_pitch, -15, 15)) * BV_PI / 180;
    desired = heading * cos(angle) + '0 0 1' * sin(angle);
    cushion = 0.44 + BV_Clamp(player.bv_depth, -1, 1) * 0.16;
    read = player.bv_read_direction;
    if (vlen(read) < 0.5) read = normalize(incoming);
    if (player.bv_isbot)
    {
        // AI chooses its platform/cushion; reach, footing and timing still grade it.
        desired = BV_BallisticVelocity(contact, player.bv_shot_target, player.bv_shot_apex);
        speed = vlen(desired);
        desired = normalize(desired);
        read = normalize(incoming);
        cushion = BV_Clamp((speed - 80) / BV_Clamp(vlen(incoming), 1, 1200), 0.2, 0.6);
    }
    normal = normalize(desired - read);
    if (vlen(normal) < 0.5) normal = '0 0 1';
    bv_shot_velocity = BV_Reflect(incoming, normal, cushion, cushion) + desired * 80;
    bv_shot_spin = bv_ball_spin * 0.06;
    bv_shot_float = 0;
    bv_shot_phase = 0;
    bv_shot_kind = BV_PASS;
    if (player.bv_action == 2) bv_shot_kind = BV_SET;
    if (incoming * normal >= -5)
    {
        // A platform facing away cannot turn the incoming ball into a perfect pass.
        bv_shot_velocity = incoming * 0.6 + desired * 30;
        bv_contact_quality = BV_Clamp(bv_contact_quality * 0.65, 0.35, 1);
        bv_contact_reason = BV_NOTE_PLATFORM;
    }
};
