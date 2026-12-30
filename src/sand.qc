// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* Play marks the raked sand: a print for each step, a furrow for each dive and a
 * dent where the ball lands. They stay until the court is raked between games.
 * Marks are drawn only. Nothing touches them, and they never change the game.
 */
var float autocvar_bv_sand_marks = 480;    // The most to keep; 0 turns them off.

// Frames of bv_prints.iqm, in the order prints.py paints them.
const float BV_PRINT_LEFT = 0;
const float BV_PRINT_RIGHT = 16;
const float BV_PRINT_HEADINGS = 16;
const float BV_PRINT_SCUFF = 32;
const float BV_PRINT_SCUFFS = 6;
const float BV_PRINT_LANDING = 38;
const float BV_PRINT_LANDINGS = 3;
const float BV_PRINT_BALL = 41;
const float BV_PRINT_BALLS = 3;
const float BV_PRINT_DIVE = 44;
const float BV_PRINT_DIVES = 12;

const float BV_PRINT_ALPHA = 0.99;         // Below 1, so the engine blends the soft edges.
const float BV_PRINT_FADE = 24;            // Marks that are fading before the oldest goes.
const float BV_PRINT_CROWD = 4.5;          // Closer marks than this churn the sand together.
const float BV_RAKE_WAIT = 2.5;            // Seconds from the last point to the first pull.
const float BV_RAKE_SPEED = 150;
const float BV_RAKE_END = 400;

.entity bv_print_next;
.float alpha;
.float bv_tread_phase, bv_tread_air, bv_tread_air_at, bv_tread_side, bv_tread_dive;
.vector bv_tread_at;
entity bv_print_first, bv_print_last;
float bv_print_count, bv_print_turn, bv_rake_at, bv_rake_x, bv_rake_puff;
float bv_sand_slope_x, bv_sand_slope_y;

// Height of the visible sand, leaving its slope in bv_sand_slope_x and _y.
float(vector position) BV_SandHeight =
{
    local float x, y, i, j, a, b, c, d;
    x = BV_Clamp((position_x + BV_RELIEF_X) / BV_RELIEF_PITCH, 0, BV_RELIEF_ACROSS - 1.001);
    y = BV_Clamp((position_y + BV_RELIEF_Y) / BV_RELIEF_PITCH, 0, BV_RELIEF_DOWN - 1.001);
    i = floor(x); j = floor(y);
    x = x - i; y = y - j;
    a = BV_ReliefCorner(i, j);
    c = BV_ReliefCorner(i + 1, j + 1);
    // Each square is two triangles that share the corners a and c.
    if (x >= y)
    {
        b = BV_ReliefCorner(i + 1, j);
        bv_sand_slope_x = b - a;
        bv_sand_slope_y = c - b;
    }
    else
    {
        d = BV_ReliefCorner(i, j + 1);
        bv_sand_slope_x = c - d;
        bv_sand_slope_y = d - a;
    }
    a = a + bv_sand_slope_x * x + bv_sand_slope_y * y;
    bv_sand_slope_x = bv_sand_slope_x / BV_RELIEF_PITCH;
    bv_sand_slope_y = bv_sand_slope_y / BV_RELIEF_PITCH;
    return a;
};

void(entity mark, entity before) BV_LiftPrint =
{
    if (before == world) bv_print_first = mark.bv_print_next;
    else before.bv_print_next = mark.bv_print_next;
    if (bv_print_last == mark) bv_print_last = before;
    bv_print_count = bv_print_count - 1;
    remove(mark);
};

// Smooth everything behind the rake. BV_RAKE_END clears the whole court.
void(float reach) BV_RakeTo =
{
    local entity mark, before, next;
    before = world;
    mark = bv_print_first;
    while (mark != world)
    {
        next = mark.bv_print_next;
        if (mark.origin_x <= reach || reach >= BV_RAKE_END) BV_LiftPrint(mark, before);
        else before = mark;
        mark = next;
    }
};

void() BV_RakeSand =
{
    bv_rake_at = 0;
    BV_RakeTo(BV_RAKE_END);
};

// A golden-ratio step varies the marks without drawing on the game's random numbers.
float(float count) BV_PrintPick =
{
    bv_print_turn = bv_print_turn + 0.618034;
    bv_print_turn = bv_print_turn - floor(bv_print_turn);
    return floor(bv_print_turn * count);
};

float(float first, float count, float yaw) BV_PrintFacing =
{
    yaw = floor(yaw * count / 360 + 0.5);
    return first + yaw - count * floor(yaw / count);
};

void(vector position, float mark_frame) BV_MarkSand =
{
    local entity mark, before, crowded, crowded_before;
    local float crowd, limit, fade;
    limit = BV_Clamp(floor(autocvar_bv_sand_marks), 0, 1024);
    // The table covers the court and its run-off. The beach beyond is trampled already.
    if (limit < 1 || fabs(position_x) > BV_RELIEF_X - 8 || fabs(position_y) > BV_RELIEF_Y - 8) return;
    position_z = 0;
    crowd = 0;
    crowded = crowded_before = before = world;
    mark = bv_print_first;
    while (mark != world)
    {
        if (fabs(mark.origin_x - position_x) < BV_PRINT_CROWD && fabs(mark.origin_y - position_y) < BV_PRINT_CROWD &&
            mark.frame < BV_PRINT_LANDING)
        {
            if (!crowd) { crowded = mark; crowded_before = before; }
            crowd = crowd + 1;
        }
        before = mark;
        mark = mark.bv_print_next;
    }
    // The third step in one place wipes out the first, and the outline of its own.
    if (crowd >= 2 && mark_frame < BV_PRINT_LANDING)
    {
        BV_LiftPrint(crowded, crowded_before);
        mark_frame = BV_PRINT_SCUFF + BV_PrintPick(BV_PRINT_SCUFFS);
    }
    while (bv_print_count >= limit) BV_LiftPrint(bv_print_first, world);
    mark = spawn();
    mark.classname = "sand_mark";
    mark.movetype = MOVETYPE_NONE;
    mark.solid = SOLID_NOT;
    mark.effects = BV_EF_NOSHADOW;
    setmodel(mark, "progs/bv_prints.iqm");
    mark.frame = mark_frame;
    mark.alpha = BV_PRINT_ALPHA;
    position_z = BV_SandHeight(position) + 0.2;
    mark.angles_x = bv_sand_slope_x * 57.3;
    mark.angles_z = bv_sand_slope_y * 57.3;
    setorigin(mark, position);
    mark.bv_print_next = world;
    if (bv_print_last == world) bv_print_first = mark;
    else bv_print_last.bv_print_next = mark;
    bv_print_last = mark;
    bv_print_count = bv_print_count + 1;
    // Old marks slump away instead of blinking out.
    fade = BV_PRINT_FADE - (limit - bv_print_count);
    mark = bv_print_first;
    while (fade > 0 && mark != world)
    {
        mark.alpha = BV_PRINT_ALPHA * BV_Clamp(1 - fade / (BV_PRINT_FADE + 1), 0.04, 1);
        fade = fade - 1;
        mark = mark.bv_print_next;
    }
};

float(entity player) BV_BodyYaw =
{
    if (player.bv_isbot) return player.angles_y;
    return player.v_angle_y;
};

// One bare foot, ahead of and to the left of the player's middle.
void(entity player, float ahead, float aside, float side) BV_Tread =
{
    local vector position, heading;
    local float yaw;
    yaw = BV_BodyYaw(player);
    heading = BV_Heading(yaw);
    position = player.origin;
    position_x = position_x + heading_x * ahead - heading_y * aside;
    position_y = position_y + heading_y * ahead + heading_x * aside;
    if (side > 0) BV_MarkSand(position, BV_PrintFacing(BV_PRINT_LEFT, BV_PRINT_HEADINGS, yaw + 5));
    else BV_MarkSand(position, BV_PrintFacing(BV_PRINT_RIGHT, BV_PRINT_HEADINGS, yaw - 5));
    player.bv_tread_side = side;
    player.bv_tread_at = player.origin;
    BV_FootSpray(position, player.velocity, !(player.flags & FL_ONGROUND));
};

float(float before, float phase, float at) BV_PhasePassed =
{
    return floor(phase - at) > floor(before - at);
};

/* Press each foot in as the body passes over it. The phases and places are those of
 * the exported gaits; test_prints.py checks them against the model.
 */
float(entity player, float before) BV_TreadGait =
{
    local float clip, phase, left, right, left_x, left_y, right_x, right_y;
    clip = player.bv_anim_clip;
    phase = player.bv_anim_phase;
    if (clip == BV_ANIM_RUN) { left = 0.135; right = 0.635; left_x = right_x = -4.6; left_y = 3.3; right_y = -3.3; }
    else if (clip == BV_ANIM_JOG) { left = 0.17; right = 0.67; left_x = right_x = -2.3; left_y = 4; right_y = -4; }
    else if (clip == BV_ANIM_BACKPEDAL) { left = 0.18; right = 0.68; left_x = right_x = 2.2; left_y = 4.6; right_y = -4.6; }
    else if (clip == BV_ANIM_SHUFFLE_L) { left = 0.165; right = 0.84; left_x = 3.8; left_y = 9.2; right_x = 1.6; right_y = -11; }
    else if (clip == BV_ANIM_SHUFFLE_R) { left = 0.34; right = 0.665; left_x = 1.6; left_y = 11; right_x = 3.8; right_y = -9.2; }
    else if (clip == BV_ANIM_CROSS_L) { left = 0.167; right = 0.667; left_x = -2.2; left_y = 4.2; right_x = 9.1; right_y = -3.6; }
    else if (clip == BV_ANIM_CROSS_R) { left = 0.667; right = 0.167; left_x = 9.1; left_y = 3.6; right_x = -2.2; right_y = -4.2; }
    else return FALSE;
    if (BV_PhasePassed(before, phase, left)) BV_Tread(player, left_x, left_y, 1);
    if (BV_PhasePassed(before, phase, right)) BV_Tread(player, right_x, right_y, -1);
    return TRUE;
};

// Watch one athlete after each animated step.
void(entity player) BV_TreadSand =
{
    local vector travel, heading;
    local float before, airborne;
    before = player.bv_tread_phase;
    player.bv_tread_phase = player.bv_anim_phase;
    airborne = !(player.flags & FL_ONGROUND);
    travel = player.origin - player.bv_tread_at;
    travel_z = 0;
    // A new rally puts everybody back in place without a walk.
    if (vlen(travel) > 90)
    {
        player.bv_tread_at = player.origin;
        player.bv_tread_air = airborne;
        player.bv_tread_air_at = time;
        return;
    }
    if (airborne)
    {
        // Both feet drive off for a jump; a dive leaves from the last stride.
        if (!player.bv_tread_air)
        {
            player.bv_tread_air_at = time;
            player.bv_tread_dive = FALSE;
            if (player.bv_dive_until <= time)
            {
                BV_Tread(player, 4, 6, 1);
                BV_Tread(player, 0, -4.4, -1);
            }
        }
        player.bv_tread_air = TRUE;
        return;
    }
    if (player.bv_dive_until > time)
    {
        // The chest ploughs one long furrow for each body length it slides.
        if (!player.bv_tread_dive || vlen(travel) > 20)
        {
            heading = player.velocity;
            heading_z = 0;
            if (vlen(heading) > 20)
                BV_MarkSand(player.origin, BV_PrintFacing(BV_PRINT_DIVE, BV_PRINT_DIVES, vectoyaw(heading)));
            player.bv_tread_dive = TRUE;
            player.bv_tread_at = player.origin;
        }
        player.bv_tread_air = FALSE;
        return;
    }
    if (player.bv_tread_air)
    {
        player.bv_tread_air = FALSE;
        player.bv_tread_at = player.origin;
        if (time - player.bv_tread_air_at > 0.2)
            BV_MarkSand(player.origin, BV_PRINT_LANDING + BV_PrintPick(BV_PRINT_LANDINGS));
        return;
    }
    if (BV_TreadGait(player, before)) return;
    // Approaches, lunges and shuffles outside a gait still take a foot at a time.
    if (vlen(travel) > 22)
    {
        if (player.bv_tread_side > 0) BV_Tread(player, 0, -4.4, -1);
        else BV_Tread(player, 0, 4.4, 1);
    }
};

void(vector position) BV_DentSand =
{
    BV_MarkSand(position, BV_PRINT_BALL + BV_PrintPick(BV_PRINT_BALLS));
};

/* After the last point the rake is pulled from one end line to the other. A new
 * game starts on level sand even if the players do not wait for it.
 */
void() BV_UpdateSand =
{
    local vector position;
    if (!bv_rake_at || time < bv_rake_at) return;
    bv_rake_x = (time - bv_rake_at) * BV_RAKE_SPEED - BV_RAKE_END;
    if (bv_rake_x >= BV_RAKE_END)
    {
        BV_RakeSand();
        return;
    }
    BV_RakeTo(bv_rake_x);
    if (time < bv_rake_puff) return;
    bv_rake_puff = time + 0.05;
    position = '0 0 0';
    position_x = bv_rake_x;
    position_y = BV_PrintPick(320) - 160;
    BV_KickSand(position, '40 0 0', 15);
};
