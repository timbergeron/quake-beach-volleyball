// SPDX-License-Identifier: GPL-2.0-or-later
/* Optional model studio, enabled only with bv_modelview. It places one exported
 * model in court lighting and captures a sequence of angles or poses:
 *   bv_modelview   1 athlete, 2 ball, 3 net, 4 athlete with ball at contact
 *   bv_modelskin, bv_modelframe, bv_modelyaw      first capture
 *   bv_modelshots, bv_modelframestep, bv_modelyawstep
 *   bv_modeldist, bv_modelheight, bv_modelpitch   camera
 *   bv_modelside, bv_modellook                    camera sidestep and yaw
 */
float bv_studio_shot, bv_studio_next, bv_studio_moving;
entity bv_studio_model, bv_studio_ball;

void(entity player) BV_ModelVisualSetup =
{
    local float kind;
    kind = cvar("bv_modelview");
    player.movetype = MOVETYPE_NOCLIP;
    player.solid = SOLID_NOT;
    player.velocity = '0 0 0';
    player.weaponmodel = "";
    player.bv_overlays = FALSE;
    bv_holder = world;
    bv_ball_state = BV_IDLE;
    bv_ball.modelindex = 0;
    bv_studio_model = spawn();
    bv_studio_model.movetype = MOVETYPE_NONE;
    bv_studio_model.solid = SOLID_NOT;
    if (kind == 1 || kind == 4) setmodel(bv_studio_model, "progs/bv_athlete.iqm");
    if (kind == 2) setmodel(bv_studio_model, "progs/bv_ball.iqm");
    if (kind == 3) setmodel(bv_studio_model, "progs/bv_net.iqm");
    setorigin(bv_studio_model, '-150 0 24');
    if (kind == 3) setorigin(bv_studio_model, '-150 0 0');
    bv_studio_model.skin = cvar("bv_modelskin");
    bv_studio_model.frame = cvar("bv_modelframe");
    if (kind == 4)
    {
        bv_studio_ball = BV_ContactShell();
        setmodel(bv_studio_ball, "progs/bv_ball.iqm");
        bv_studio_ball.frame = BV_SetCap('0 0 -1');
    }
    bv_studio_model.angles_y = cvar("bv_modelyaw");
    bv_studio_shot = 0;
    bv_studio_moving = FALSE;
    bv_studio_next = 1.5;
};

void() BV_ModelVisualObserve =
{
    local vector camera, pocket;
    local float lane;
    if (bv_studio_ball != world)
    {
        lane = BV_LANE_FRONT;
        if (bv_studio_model.frame == BV_ANIM_SET_SPLIT) lane = BV_LANE_LOW;
        if (bv_studio_model.frame == BV_ANIM_SET || bv_studio_model.frame == BV_ANIM_SET_SPLIT ||
            bv_studio_model.frame == BV_ANIM_BACK_SET || bv_studio_model.frame == BV_ANIM_JUMP_SET)
            pocket = BV_SetPocket(lane, FALSE, 0);
        else
        {
            bv_studio_ball.frame = 0;
            pocket = BV_ReboundPoint(bv_studio_model.frame, FALSE);
        }
        setorigin(bv_studio_ball, bv_studio_model.origin +
            BV_Heading(bv_studio_model.angles_y) * pocket_x +
            BV_Heading(bv_studio_model.angles_y + 90) * pocket_y + '0 0 1' * pocket_z);
    }
    camera = bv_studio_model.origin;
    camera_x = camera_x - cvar("bv_modeldist");
    camera_y = camera_y + cvar("bv_modelside");
    camera_z = camera_z + cvar("bv_modelheight") - 27;
    setorigin(self, camera);
    self.v_angle = '0 0 0';
    self.v_angle_x = cvar("bv_modelpitch");
    self.v_angle_y = cvar("bv_modellook");
    self.angles = self.v_angle;
    self.fixangle = TRUE;
    if (time < bv_studio_next) return;
    if (bv_studio_moving)
    {
        // Let the engine's pose and angle blending settle before a capture.
        bv_studio_moving = FALSE;
        bv_studio_model.frame = cvar("bv_modelframe") + bv_studio_shot * cvar("bv_modelframestep");
        bv_studio_model.angles_y = cvar("bv_modelyaw") + bv_studio_shot * cvar("bv_modelyawstep");
        bv_studio_next = time + 0.4;
        return;
    }
    if (bv_studio_shot >= cvar("bv_modelshots"))
    {
        dprint("BEACH MODEL VIEW DONE\n");
        localcmd("quit\n");
        bv_studio_next = time + 10;
        return;
    }
    localcmd("screenshot tga\n");
    bv_studio_shot = bv_studio_shot + 1;
    bv_studio_moving = TRUE;
    bv_studio_next = time + 0.1;
};
