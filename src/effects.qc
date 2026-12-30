// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
/* Sand dragged up by feet, drawn by the engine's FTE particle script in
 * resources/particles/bv.cfg. It runs on the client with its own random numbers, so
 * nothing here can change the game. In match footage only hard footwork moves sand you
 * can see. The ball, a dropped knee and an ordinary step leave just their marks.
 */
const float BV_FX_CLASSIC = 0.12;          // Plain engine particles for each percent.
const float BV_FX_STRIDE = 110;            // A slower foot only presses the sand.
float bv_fx_ready, bv_fx_sand;

// The name's first part makes the client load particles/bv.cfg.
void() BV_LoadEffects =
{
    bv_fx_ready = checkextension("FTE_SV_POINTPARTICLES");
    if (bv_fx_ready) bv_fx_sand = particleeffectnum("bv.sand");
};

// Drag a low sheet of sand along with whatever pushed it. The amount is a percentage.
void(vector position, vector push, float amount) BV_KickSand =
{
    // The beach falls away into the sea from here.
    if (position_y > 340) return;
    position_z = BV_SAND_TOP;
    amount = floor(BV_Clamp(amount, 1, 100));
    if (!bv_fx_ready)
    {
        particle(position, '0 0 10', 120, amount * BV_FX_CLASSIC);
        return;
    }
    push_z = 0;
    if (vlen(push) > 100) push = normalize(push) * 100;
    pointparticles(bv_fx_sand, position, '0 0 0.8' + push * 0.01, amount);
};

// Sand follows the foot that drags it. A jump digs in even from a standstill.
void(vector position, vector travel, float jumping) BV_FootSpray =
{
    local float amount;
    travel_z = 0;
    amount = (vlen(travel) - BV_FX_STRIDE) * 0.6;
    if (jumping) amount = 20 + vlen(travel) * 0.2;
    if (amount > 0) BV_KickSand(position, travel, amount);
};
