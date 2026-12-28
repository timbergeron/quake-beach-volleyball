// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* A block is a moving hand surface, not a charged attack. Contact remains on
 * the defender's side of the tape: a set/toss cannot be stolen across the net.
 * The existing 65 cm jump and authored block clips define its reach/window.
 */
void(entity player) BV_ResetBlock =
{
    player.bv_blocking = FALSE;
    player.bv_peel_until = 0;
    player.bv_block_started = 0;
    player.bv_block_jump_at = 0;
    player.bv_fold_clip = 0;
    player.bv_block_contacted = FALSE;
    player.bv_takeoff_at = 0;
    player.bv_defense_role = 0;
};

float(entity player) BV_CanBlock =
{
    local vector facing;
    if (!bv_match || bv_match_phase != BV_MATCH_RALLY || bv_ball_state != BV_LIVE)
        return FALSE;
    if (player != bv_match_owner && player != bv_partner &&
        player != bv_opponent1 && player != bv_opponent2) return FALSE;
    if (bv_touch_team == BV_Team(player) || !bv_touch_team || bv_serve_pending)
        return FALSE;
    if (bv_last_player == world) return FALSE;
    if (bv_last_player.bv_kind == BV_SERVE) return FALSE;
    facing = BV_Heading(player.v_angle_y);
    if (!player.bv_block_started && facing_x * BV_Team(player) > -0.35) return FALSE;
    if (player.origin_x * BV_Team(player) < 18 || fabs(player.origin_x) > 42 ||
        fabs(player.origin_y) > 115 || player.bv_dive_until > time ||
        player.bv_recover_until > time) return FALSE;
    return TRUE;
};

void(entity player) BV_BeginBlock =
{
    local vector normal;
    player.bv_blocking = TRUE;
    player.bv_preparing = 0;
    player.bv_armed_until = 0;
    player.bv_aim_locked = FALSE;
    player.bv_charge = 0;
    player.bv_timing = 0;
    player.bv_receive_committed = FALSE;
    if (!(player.flags & FL_ONGROUND) && !player.bv_block_started)
    {
        player.bv_fold_clip = 0;
        player.bv_block_started = player.bv_takeoff_at;
        // Late input cannot restart a jump's contact window.
        if (!player.bv_block_started) player.bv_block_started = time - 0.5;
        player.bv_block_lane = player.origin_y;
        normal = BV_Heading(player.v_angle_y);
        normal_x = -BV_Team(player);
        normal_y = BV_Clamp(normal_y, -0.28, 0.28);
        normal_z = 0.12;
        player.bv_block_normal = normalize(normal);
    }
};

float(entity player) BV_BlockInput =
{
    if (player.flags & FL_ONGROUND)
    {
        player.bv_block_started = 0;
    player.bv_block_jump_at = 0;
        player.bv_block_contacted = FALSE;
    }
    if (!player.bv_menu_active && player.button3 && !player.button0 && BV_CanBlock(player))
    {
        BV_BeginBlock(player);
        return TRUE;
    }
    player.bv_blocking = FALSE;
    return FALSE;
};

// Separate sphere sweeps keep the space above the thumbs open. Test the
// defender's part of the segment only, even when the hands penetrate.
float bv_block_fraction, bv_pad_hand, bv_block_hand;
vector bv_pad_normal, bv_block_surface;

void(entity player, vector start, vector delta, vector center, float radius, float tip, float hand) BV_BlockPad =
{
    local vector point, normal;
    local float entry;
    entry = BV_HandEntry(start - center, delta, radius + BV_RADIUS);
    if (entry < 0 || entry > bv_block_fraction) return;
    if (entry == bv_block_fraction && (!tip || start_z < center_z)) return;
    point = start + delta * entry;
    if (BV_EquipmentSweepRadius(center, point, 0)) return;
    traceline(center, point, TRUE, player);
    if (trace_fraction != 1) return;
    bv_block_fraction = entry;
    normal = player.bv_block_normal;
    // The flat heel of the hand stuffs the ball. The outside fingers
    // turn a glance sideways and a high brush deflects upward.
    if (tip)
    {
        normal_y = normal_y + BV_Clamp((point_y - center_y) * 0.09, -0.32, 0.32);
        normal_z = normal_z + BV_Clamp((point_z - center_z) * 0.11, 0.08, 0.42);
    }
    bv_pad_normal = normalize(normal);
    bv_pad_hand = -hand * BV_Team(player);
};

// The client blends block samples 4 -> 7 from 200 to 300 ms.
// Track the heel of each hand as it moves from overhead into the press.
// Keep the fully extended pad through the last playable blend (sample 11).
float(float age) BV_BlockExtension =
{
    return BV_Clamp((age - 0.20) / 0.1, 0, 1);
};

float(entity player, vector start, vector finish, float future) BV_BlockSweep =
{
    local vector center, delta, palm;
    local float side, age, clip, hand, count, press;
    if (!player.bv_blocking || !player.bv_block_started || player.bv_block_contacted ||
        (player.flags & FL_ONGROUND)) return FALSE;
    age = time + future - player.bv_block_started;
    // Allow the authored arms to rise before enabling the hand surface.
    if (age < 0.18 || age > 0.50) return FALSE;
    side = BV_Team(player);
    if (fabs(player.origin_x) > 42) return FALSE;
    if ((finish_x - start_x) * side <= 0) return FALSE;
    center = player.origin;
    center_z = BV_Clamp(center_z + player.velocity_z * future -
        0.5 * BV_Clamp(autocvar_bv_gravity, 100, 800) * future * future, 24, 256);
    if (center_z + 51 <= BV_NET_HEIGHT || finish_x * side < 0) return FALSE;
    press = BV_BlockExtension(age);
    center_x = center_x - side * (9 + 13 * press);
    center_z = center_z + 2.4 * (1 - press);
    // The chosen lane moves both palms together and stays committed.
    if (player.bv_anim_clip == BV_ANIM_BLOCK_L) center_y = center_y - side * 5.5;
    if (player.bv_anim_clip == BV_ANIM_BLOCK_R) center_y = center_y + side * 5.5;
    clip = 0;
    if (start_x * side < 0) clip = -start_x / (finish_x - start_x);
    start = start + (finish - start) * clip;
    delta = finish - start;
    bv_block_fraction = 2;
    // At a clipped entry both palms can overlap the ball. Resolve the
    // nearer one first, so the same hand owns the fold and the deflection.
    hand = -1;
    if (start_y >= center_y) hand = 1;
    count = 0;
    while (count < 2)
    {
        palm = center + '0 1 0' * (hand * 5.1) + '0 0 47.8';
        BV_BlockPad(player, start, delta, palm, 2.7, FALSE, hand);
        palm_y = center_y + hand * 6.3;
        palm_z = center_z + 50.5;
        palm_x = center_x - side * (0.8 * press);
        BV_BlockPad(player, start, delta, palm, 0.8, TRUE, hand);
        hand = -hand;
        count = count + 1;
    }
    if (bv_block_fraction > 1) return FALSE;
    // Both heels of the hands must cover the same ball at first impact.
    // Leave late touches and brushes to the individual pads.
    if (age >= 0.24 && age <= 0.41)
    {
        palm = start + delta * bv_block_fraction - center - '0 0 47.8';
        palm_y = fabs(palm_y) + 5.1;
        if (vlen(palm) <= 2.7 + BV_RADIUS)
        {
            bv_pad_hand = 0;
            bv_pad_normal = player.bv_block_normal;
            bv_pad_normal_z = -0.34;
            bv_pad_normal = normalize(bv_pad_normal);
        }
    }
    bv_block_fraction = clip + (1 - clip) * bv_block_fraction;
    return TRUE;
};

float(vector start, vector finish) BV_FindBlock =
{
    local entity player;
    local float earliest;
    earliest = 2;
    bv_block_actor = world;
    player = find(world, classname, "player");
    while (player != world)
    {
        if (BV_CanBlock(player) && BV_BlockSweep(player, start, finish, 0))
        {
            if (bv_block_fraction < earliest)
            {
                earliest = bv_block_fraction;
                bv_block_actor = player;
                bv_block_surface = bv_pad_normal;
                bv_block_hand = bv_pad_hand;
            }
        }
        player = find(player, classname, "player");
    }
    if (bv_block_actor == world) return FALSE;
    bv_block_point = start + (finish - start) * earliest;
    return TRUE;
};

void(vector incoming) BV_BlockContact =
{
    local entity player;
    local vector outgoing;
    player = bv_block_actor;
    if (!BV_MatchContact(player)) return;
    bv_touch_was_block = TRUE;
    outgoing = BV_Reflect(incoming, bv_block_surface, 0.45, 0.8);
    setorigin(bv_ball, bv_block_point + bv_block_surface * 0.08);
    bv_ball.velocity = outgoing;
    bv_ball_spin = bv_ball_spin * 0.2;
    bv_ball_float = 0;
    bv_live_time = 0;
    bv_net_touched = bv_under_net = bv_antenna_touched = FALSE;
    bv_last_player = player;
    player.bv_block_contacted = TRUE;
    player.bv_fold_clip = BV_ANIM_FOLD_C_L;
    if (player.bv_anim_clip == BV_ANIM_BLOCK_L) player.bv_fold_clip = BV_ANIM_FOLD_L_L;
    if (player.bv_anim_clip == BV_ANIM_BLOCK_R) player.bv_fold_clip = BV_ANIM_FOLD_R_L;
    if (bv_block_hand < 0) player.bv_fold_clip = player.bv_fold_clip + BV_ANIM_FOLD_C_L_COUNT;
    if (!bv_block_hand)
    {
        player.bv_fold_clip = BV_ANIM_ROOF_C;
        if (player.bv_anim_clip == BV_ANIM_BLOCK_L) player.bv_fold_clip = BV_ANIM_ROOF_L;
        if (player.bv_anim_clip == BV_ANIM_BLOCK_R) player.bv_fold_clip = BV_ANIM_ROOF_R;
    }
    player.bv_contact_latched = TRUE;
    player.bv_latch_offset = bv_block_point - player.origin;
    player.bv_latch_radius = 20;
    player.bv_last_contact = time;
    player.bv_kind = BV_BLOCK;
    player.bv_last_speed = vlen(outgoing) / 32;
    player.bv_feedback_at = time;
    player.bv_last_result = 0;
    player.bv_message = "BLOCK - two touches left";
    player.bv_contact_note = BV_NOTE_CLEAN;
    player.bv_quality = 1;
    sound(bv_ball, 1, "beach/pass.wav", 0.8, 1);
};
