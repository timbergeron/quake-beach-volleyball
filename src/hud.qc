// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
float bv_hud_ready, bv_capture_done, bv_play_hud_reported;
float bv_play_reach_reported, bv_play_preview_reported;
float bv_play_timing_reported, bv_play_quality_reported;
float bv_match_hud_reported, bv_match_point_reported, bv_change_reported;
float bv_ui_font, bv_ui_rounded;
var float bv_ui_scale = 1;
// Physical pixels per CSQC unit, and an offset for moving a drawn group.
var float bv_ui_density = 1;
vector bv_ui_shift;
// Extra training information is opt-in and independent of the landing guide.
var float autocvar_bv_court_map = 0;
var float autocvar_bv_coaching = 0;
var float autocvar_bv_shot_details = 0;
var float autocvar_bv_hud_style = 0;
float bv_net_hud_reported, bv_receive_hud_reported;
float(vector viewport) BV_MenuDraw;
void() BV_MenuInit;
void() BV_MenuTestFrame;

const vector BV_UI_TEXT = '0.94 0.97 0.98';
const vector BV_UI_MUTED = '0.7 0.77 0.83';
const vector BV_UI_GOOD = '0.52 0.94 0.72';
const vector BV_UI_GOLD = '1 0.79 0.43';
const vector BV_UI_WARN = '1 0.61 0.45';
const vector BV_UI_OPPONENT = '1 0.35 0.35';

// Measure exactly what BV_Glyphs draws, in the same units as the em size.
float(string text, float em, float face) BV_GlyphsWidth =
{
    local float i, width, character, previous;
    if (!bv_ui_font) return strlen(text) * em * 0.7;
    width = 0; previous = 0;
    for (i = 0; i < strlen(text); i = i + 1)
    {
        character = str2chr(text, i);
        if (face == BV_FACE_TITLE) width = width + BV_GlyphKern(previous, character);
        width = width + BV_GlyphAdvance(face, character);
        previous = character;
    }
    return width * em;
};

// Text sits on a baseline snapped to a physical pixel, from the atlas baked
// nearest its physical size. Ellipsis is a final guard for unusual widths.
void(float x, float baseline, string text, float em, float face, vector color,
    float alpha, float width) BV_Glyphs =
{
    local vector position, size, source, extent;
    local float i, character, previous, length, pixels, ratio;
    local string atlas;
    if (width <= 0 || alpha <= 0) return;
    if (BV_GlyphsWidth(text, em, face) > width)
    {
        length = strlen(text);
        while (length > 0 && BV_GlyphsWidth(strcat(substring(text, 0, length), "..."), em, face) > width)
            length = length - 1;
        text = strcat(substring(text, 0, length), "...");
    }
    x = x + bv_ui_shift_x;
    baseline = baseline + bv_ui_shift_y;
    position = '0 0 0';
    if (!bv_ui_font)
    {
        position_x = x; position_y = baseline - em * 0.8;
        size = '0.7 1 0' * em;
        drawstring(position * bv_ui_scale, text, size * bv_ui_scale, color, alpha, 0);
        return;
    }
    pixels = bv_ui_scale * bv_ui_density;
    x = BV_Round(x * pixels) / bv_ui_density;
    baseline = BV_Round(baseline * pixels) / bv_ui_density;
    em = em * bv_ui_scale;
    atlas = BV_FontAtlas(face, em * bv_ui_density);
    ratio = em / bv_font_size;
    // Within a few percent, one texel per pixel is sharper than exact size.
    if (fabs(ratio * bv_ui_density - 1) < 0.046) ratio = 1 / bv_ui_density;
    size = '1 1 0' * bv_font_cell * ratio;
    position_y = baseline - bv_font_baseline * ratio;
    extent = '0.0625 0 0'; extent_y = 1 / 6;
    source = '0 0 0'; previous = 0;
    for (i = 0; i < strlen(text); i = i + 1)
    {
        character = str2chr(text, i);
        if (character < 32 || character > 126) character = 63;
        if (face == BV_FACE_TITLE) x = x + BV_GlyphKern(previous, character) * em;
        source_y = floor(character / 16);
        source_x = (character - source_y * 16) * 0.0625;
        source_y = (source_y - 2) / 6;
        position_x = x - bv_font_pen * ratio;
        if (character != 32) drawsubpic(position, size, atlas, source, extent, color, alpha, 0);
        x = x + BV_GlyphAdvance(face, character) * em;
        previous = character;
    }
};

// The court HUD places text by the top of its line box.
void(float x, float y, float width, float height, vector color, float alpha) BV_Box =
{
    local vector position, size;
    if (width <= 0 || height <= 0 || alpha <= 0) return;
    position = '0 0 0';
    size = '0 0 0';
    position_x = x + bv_ui_shift_x;
    position_y = y + bv_ui_shift_y;
    size_x = width;
    size_y = height;
    drawfill(position * bv_ui_scale, size * bv_ui_scale, color, alpha, 0);
};

void(float x, float y, float width, float height, float radius, vector color, float alpha) BV_RoundBox =
{
    local vector position, size;
    if (width <= 0 || height <= 0 || alpha <= 0) return;
    if (!bv_ui_rounded)
    {
        BV_Box(x, y, width, height, color, alpha);
        return;
    }
    position = '0 0 0';
    size = '0 0 0';
    position_x = x + bv_ui_shift_x;
    position_y = y + bv_ui_shift_y;
    size_x = width;
    size_y = height;
    drawroundedrect(position * bv_ui_scale, size * bv_ui_scale, color, alpha, radius * bv_ui_scale);
};

// A true circle centred on x, y.
void(float x, float y, float width, vector color, float alpha) BV_Disc =
{
    local vector position, size;
    local float pixels, texels;
    local string picture;
    pixels = width * bv_ui_scale * bv_ui_density;
    texels = 72; picture = "gfx/bv_menu_disc72.tga";
    if (pixels <= 48) { texels = 40; picture = "gfx/bv_menu_disc40.tga"; }
    if (pixels <= 30) { texels = 24; picture = "gfx/bv_menu_disc24.tga"; }
    if (pixels <= 20) { texels = 16; picture = "gfx/bv_menu_disc16.tga"; }
    if (pixels <= 10) { texels = 8; picture = "gfx/bv_menu_disc8.tga"; }
    // The artwork carries one clear texel around the circle.
    width = width * (texels + 2) / texels;
    position = '0 0 0';
    position_x = x - width * 0.5 + bv_ui_shift_x; position_y = y - width * 0.5 + bv_ui_shift_y;
    size = '1 1 0' * width;
    drawsubpic(position * bv_ui_scale, size * bv_ui_scale, picture, '0 0 0', '1 1 0',
        color, alpha, 0);
};

// The menu and the controls sheet share one canvas, 640 units tall and never
// narrower than 800. It follows the window, not the engine's HUD scale.
vector(vector viewport) BV_CanvasBegin =
{
    local vector physical;
    physical = viewport;
    if (checkbuiltin(getproperty)) physical = getproperty(205);
    if (physical_x <= 0 || physical_y <= 0) physical = viewport;
    bv_ui_density = physical_y / viewport_y;
    bv_ui_scale = physical_y / 640;
    if (physical_x / 800 < bv_ui_scale) bv_ui_scale = physical_x / 800;
    bv_ui_scale = bv_ui_scale / bv_ui_density;
    return viewport / bv_ui_scale;
};

string(float mode) BV_ModeLabel =
{
    if (mode == 1) return "Receive drill";
    if (mode == 2) return "Setting drill";
    if (mode == 3) return "Attack drill";
    return "Serve practice";
};

string(float side) BV_SideLabel =
{
    if (fabs(side) < 0.005) return "Side 0";
    if (side < 0) return strcat("Left ", ftos(BV_Round(-side * 100)));
    return strcat("Right ", ftos(BV_Round(side * 100)));
};

string(float top) BV_TopLabel =
{
    if (top < -0.005) return strcat("Back ", ftos(BV_Round(-top * 100)));
    return strcat("Top ", ftos(BV_Round(top * 100)));
};

string(float depth) BV_DepthLabel =
{
    if (fabs(depth) < 0.005) return "Mid depth";
    if (depth < 0) return strcat("Short ", ftos(BV_Round(-depth * 100)), "%");
    return strcat("Deep ", ftos(BV_Round(depth * 100)), "%");
};

string(float result) BV_ResultLabel =
{
    if (result == BV_RESULT_TARGET) return "On target";
    if (result == BV_RESULT_IN) return "In court";
    if (result == BV_RESULT_OUT) return "Out";
    if (result == BV_RESULT_OWN) return "Own court";
    if (result == BV_RESULT_UNDER) return "Under net";
    if (result == BV_RESULT_NET) return "Net";
    if (result == BV_RESULT_ANTENNA) return "Antenna";
    return "Missed contact";
};

string(float reason) BV_PointLabel =
{
    if (reason == BV_RESULT_OUT) return "Out";
    if (reason == BV_RESULT_UNDER) return "Under net";
    if (reason == BV_RESULT_ANTENNA) return "Antenna";
    if (reason == BV_POINT_DOUBLE) return "Double contact";
    if (reason == BV_POINT_CHANGE) return "Change ends";
    if (reason == BV_POINT_FOUR) return "Four touches";
    return "Ball down";
};

vector(float result) BV_ResultColor =
{
    if (result == BV_RESULT_TARGET || result == BV_RESULT_IN) return BV_UI_GOOD;
    return BV_UI_WARN;
};

// A dark rim keeps players and ball apart where they meet.
void(float x, float y, float slot, vector color, float width, float outline) BV_MapPoint =
{
    local float px, py;
    px = x + BV_Clamp(60 + getstatf(slot) * 96 / 512, 5, 115);
    py = y + BV_Clamp(38 + getstatf(slot + 1) * 48 / 256, 7, 69);
    BV_Disc(px, py, width + 2, '0.03 0.07 0.13', 1);
    BV_Disc(px, py, width, color, 1);
    if (outline) BV_Disc(px, py, width - 2.4, '0.03 0.07 0.13', 1);
};

float bv_help_seen, bv_help_since, bv_help_alpha;

void(float x, float y, string key, string action) BV_HelpRow =
{
    local float width;
    width = BV_GlyphsWidth(key, 13, BV_FACE_BOLD) + 20;
    if (width < 30) width = 30;
    BV_RoundBox(x, y, width, 26, 7, '1 1 1', 0.15 * bv_help_alpha);
    BV_Glyphs(x + (width - BV_GlyphsWidth(key, 13, BV_FACE_BOLD)) * 0.5, y + 17.7,
        key, 13, BV_FACE_BOLD, '1 1 1', bv_help_alpha, width);
    BV_Glyphs(x + 84, y + 18.4, action, 15, BV_FACE_TEXT, '0.88 0.92 0.96', bv_help_alpha, 280);
};

void(vector viewport) BV_Help =
{
    local float x, y, row, old_scale, now;
    old_scale = bv_ui_scale;
    viewport = BV_CanvasBegin(viewport);
    now = gettime();
    if (now - bv_help_seen > 0.25 || now < bv_help_seen) bv_help_since = now;
    bv_help_seen = now;
    bv_help_alpha = 1 - BV_Clamp((now - bv_help_since) * 6, 0, 1);
    bv_help_alpha = 1 - bv_help_alpha * bv_help_alpha * bv_help_alpha;
    // Scripted captures run faster than the real clock.
    if (cvar("bv_visualtest")) bv_help_alpha = 1;
    BV_Box(0, 0, viewport_x, viewport_y, '0.01 0.045 0.09', 0.88 * bv_help_alpha);
    x = 64; if (viewport_x < 900) x = 44;
    BV_Glyphs(x - BV_GlyphBearing(BV_FACE_TITLE, 67) * 44, 136, "Controls", 44, BV_FACE_TITLE, '1 1 1', bv_help_alpha, 400);
    BV_Glyphs(x - 1, 167, "Hold a shot to prepare. Release to hit.", 17, BV_FACE_TEXT, '0.76 0.82 0.88', bv_help_alpha, 600);
    y = 236; row = 36;
    BV_Glyphs(x - 1, y - 14, "Move and play", 13, BV_FACE_BOLD, '1 0.78 0.24', bv_help_alpha, 300);
    BV_HelpRow(x, y, "WASD", "Move");
    BV_HelpRow(x, y + row, "Mouse", "Look");
    BV_HelpRow(x, y + row * 2, "LMB", "Pass or spike");
    BV_HelpRow(x, y + row * 3, "RMB", "Set or roll. In the air, block");
    BV_HelpRow(x, y + row * 4, "Space", "Jump");
    BV_HelpRow(x, y + row * 5, "Ctrl", "Dive");
    BV_HelpRow(x, y + row * 6, "Shift", "Hold, then look to aim");
    BV_HelpRow(x, y + row * 7, "R / T", "Serve again, or feed a ball");
    BV_HelpRow(x, y + row * 8, "1 ~ 5", "Four drills, then doubles");
    x = x + 384;
    BV_Glyphs(x - 1, y - 14, "Shape your shot", 13, BV_FACE_BOLD, '1 0.78 0.24', bv_help_alpha, 300);
    BV_HelpRow(x, y, "Wheel", "Arc");
    BV_HelpRow(x, y + row, "Q / E", "Side spin");
    BV_HelpRow(x, y + row * 2, "Z", "Topspin or backspin");
    BV_HelpRow(x, y + row * 3, "MMB", "Reset spin");
    BV_HelpRow(x, y + row * 4, "F / V", "Depth. Receiving, cushion");
    BV_HelpRow(x, y + row * 5, "B", "Reset depth");
    BV_HelpRow(x, y + row * 6, "C", "Auto contact");
    BV_HelpRow(x, y + row * 7, "J", "Landing guide");
    BV_HelpRow(x, y + row * 8, "G", "Serve type");
    BV_Glyphs(x - 385, 612, "H to play   `   Esc for the menu", 13, BV_FACE_TEXT, '0.65 0.7 0.75', bv_help_alpha, 400);
    bv_ui_scale = old_scale;
};

void(float x, float y) BV_MapTargets =
{
    local float column, row, center, px, py;
    column = 0;
    while (column < 4)
    {
        center = -208;
        if (column == 1) center = -80;
        if (column == 2) center = 80;
        if (column == 3) center = 208;
        px = x + 60 + center * 96 / 512;
        row = 0;
        while (row < 3)
        {
            py = y + 38 + (row - 1) * 92 * 48 / 256;
            BV_RoundBox(px - 28 * 96 / 512, py - 26 * 48 / 256,
                56 * 96 / 512, 52 * 48 / 256, 2, '1 1 1', 0.17);
            row = row + 1;
        }
        column = column + 1;
    }
};

void() BV_VisualCapture =
{
    if (!bv_hud_ready)
    {
        bv_hud_ready = TRUE;
        dprint("BEACH HUD READY\n");
        if (cvar("bv_visualtest") || cvar("bv_playtest") || cvar("bv_receivetest") || cvar("bv_handview") || cvar("bv_modelview"))
            localcmd("con_notifytime 0\ncon_notifylines 0\nscr_fade 0\nscr_conspeed 100000\n");
    }
    if (cvar("bv_visualtest") && time > 2 && !bv_capture_done)
    {
        bv_capture_done = 1;
        localcmd("screenshot tga\n");
        if (cvar("bv_visualtest") == 2) localcmd("set bv_help 0\n");
    }
    if (cvar("bv_visualtest") == 2 && time > 2.2 && bv_capture_done == 1)
    {
        bv_capture_done = 2;
        localcmd("screenshot tga\n");
    }
    if ((cvar("bv_visualtest") == 1 && time > 2.2 && bv_capture_done == 1) ||
        (cvar("bv_visualtest") == 2 && time > 2.4 && bv_capture_done == 2))
    {
        bv_capture_done = 3;
        localcmd("quit\n");
    }
};

// On-court surfaces stay small and quiet; the menu owns persistent controls.
void(float x, float y, float width, float height, float alpha) BV_HudSurface =
{
    BV_RoundBox(x, y, width, height, 8, '0.008 0.045 0.095', 0.82 * alpha);
};

// A score figure whose right (1) or left (0) edge is x.
// Live play sets these; the menu's gallery leaves them at rest.
float bv_score_home_glow, bv_score_away_glow;

// glow warms a figure that has just gone up.
void(float x, float baseline, float score, float em, float right, float glow, float alpha) BV_HudFigure =
{
    x = x - BV_GlyphsWidth(ftos(score), em, BV_FACE_BOLD) * right;
    BV_Glyphs(x, baseline, ftos(score), em, BV_FACE_BOLD,
        BV_UI_TEXT + ('1 0.78 0.24' - BV_UI_TEXT) * glow, alpha, 60);
};

// Shared by live play and the menu gallery so previews cannot drift apart.
void(float x, float y, float style, float home, float away, float team, float alpha) BV_HudMatchScore =
{
    local vector blue, red;
    local float serve;
    blue = '0.49 0.76 1'; red = BV_UI_OPPONENT;
    // Digits hang from the middle, so one and two figures stay balanced.
    if (style == 1)
    {
        BV_RoundBox(x, y, 150, 46, 7, '0.025 0.045 0.06', 0.9 * alpha);
        BV_RoundBox(x + 4, y + 4, 70, 38, 4, '0.1 0.31 0.54', alpha);
        BV_RoundBox(x + 76, y + 4, 70, 38, 4, '0.56 0.15 0.18', alpha);
        BV_Glyphs(x + 12, y + 17, "Blue", 9, BV_FACE_BOLD, BV_UI_TEXT, alpha, 30);
        BV_Glyphs(x + 84, y + 17, "Red", 9, BV_FACE_BOLD, BV_UI_TEXT, alpha, 30);
        BV_HudFigure(x + 66, y + 32, home, 25, 1, bv_score_home_glow, alpha);
        BV_HudFigure(x + 138, y + 32, away, 25, 1, bv_score_away_glow, alpha);
        serve = x + 14.5; if (team >= 0) serve = x + 86.5;
        BV_Disc(serve, y + 31, 5, BV_UI_GOLD, alpha);
        return;
    }
    if (style == 2)
    {
        BV_RoundBox(x, y, 166, 38, 5, '0.025 0.035 0.045', 0.94 * alpha);
        BV_RoundBox(x + 6, y + 8, 3, 22, 1.5, blue, alpha);
        BV_RoundBox(x + 157, y + 8, 3, 22, 1.5, red, alpha);
        BV_Glyphs(x + 16, y + 16.5, "Blue", 9, BV_FACE_BOLD, BV_UI_MUTED, alpha, 30);
        BV_Glyphs(x + 150 - BV_GlyphsWidth("Red", 9, BV_FACE_BOLD), y + 16.5, "Red", 9, BV_FACE_BOLD, BV_UI_MUTED, alpha, 30);
        BV_HudFigure(x + 74, y + 28.5, home, 26, 1, bv_score_home_glow, alpha);
        BV_HudFigure(x + 92, y + 28.5, away, 26, 0, bv_score_away_glow, alpha);
        BV_Glyphs(x + 83 - BV_GlyphsWidth("~", 11, BV_FACE_TEXT) * 0.5, y + 23, "~", 11, BV_FACE_TEXT, BV_UI_MUTED, alpha, 12);
        serve = x + 18.5; if (team >= 0) serve = x + 147.5;
        BV_Disc(serve, y + 26, 5, BV_UI_GOLD, alpha);
        return;
    }
    BV_HudSurface(x, y, 148, 30, alpha);
    BV_Glyphs(x + 12, y + 18.6, "Blue", 10, BV_FACE_BOLD, blue, alpha, 30);
    BV_Glyphs(x + 136 - BV_GlyphsWidth("Red", 10, BV_FACE_BOLD), y + 18.6, "Red", 10, BV_FACE_BOLD, red, alpha, 30);
    BV_HudFigure(x + 66, y + 21.2, home, 17, 1, bv_score_home_glow, alpha);
    BV_HudFigure(x + 82, y + 21.2, away, 17, 0, bv_score_away_glow, alpha);
    BV_Glyphs(x + 74 - BV_GlyphsWidth("~", 10, BV_FACE_TEXT) * 0.5, y + 18.6, "~", 10, BV_FACE_TEXT, BV_UI_MUTED, alpha, 12);
    serve = x + 39; if (team >= 0) serve = x + 111;
    BV_Disc(serve, y + 15, 4, BV_UI_GOLD, alpha);
};

float bv_score_home, bv_score_away, bv_score_home_at, bv_score_away_at;

// Seconds since a moment, as a value easing from 1 to 0 over a duration.
float(float since, float duration) BV_HudFade =
{
    local float rest;
    if (!since || time < since) return 0;
    rest = 1 - BV_Clamp((time - since) / duration, 0, 1);
    return rest * rest * (3 - 2 * rest);
};

void(vector viewport) BV_HudScore =
{
    local float width, height, home, away;
    local string label, note;
    if (getstatf(BV_STAT_MATCH))
    {
        home = getstatf(BV_STAT_HOME_SCORE); away = getstatf(BV_STAT_AWAY_SCORE);
        if (home > bv_score_home) bv_score_home_at = time;
        if (away > bv_score_away) bv_score_away_at = time;
        bv_score_home = home; bv_score_away = away;
        bv_score_home_glow = BV_HudFade(bv_score_home_at, 2.2);
        bv_score_away_glow = BV_HudFade(bv_score_away_at, 2.2);
        BV_HudMatchScore(12, 12, autocvar_bv_hud_style, home, away, getstatf(BV_STAT_SERVE_TEAM), 1);
        bv_score_home_glow = 0; bv_score_away_glow = 0;
        return;
    }
    label = BV_ModeLabel(getstatf(BV_STAT_MODE));
    note = "";
    if (autocvar_bv_shot_details && getstatf(BV_STAT_ATTEMPTS))
        note = strcat(ftos(getstatf(BV_STAT_TARGETS)), " of ", ftos(getstatf(BV_STAT_ATTEMPTS)), " on target");
    width = BV_GlyphsWidth(label, 11, BV_FACE_BOLD);
    height = 26;
    if (note != "")
    {
        height = 41;
        width = BV_Clamp(BV_GlyphsWidth(note, 10, BV_FACE_TEXT), width, 200);
        BV_HudSurface(12, 12, width + 24, height, 1);
        BV_Glyphs(24, 43.5, note, 10, BV_FACE_TEXT, BV_UI_MUTED, 1, width + 1);
    }
    else BV_HudSurface(12, 12, width + 24, height, 1);
    BV_Glyphs(24, 29, label, 11, BV_FACE_BOLD, BV_UI_TEXT, 1, width + 1);
};

// One centred line of the cue card.
void(float x, float baseline, string text, float em, float face, vector color, float alpha, float width) BV_HudLine =
{
    local float size;
    size = BV_Clamp(BV_GlyphsWidth(text, em, face), 0, width);
    BV_Glyphs(x - size * 0.5, baseline, text, em, face, color, alpha, width + 1);
};

float bv_result_since;

// A finished match earns the one large moment on court.
void(vector viewport) BV_HudResult =
{
    local float x, y, width, alpha, home, away;
    local string title, score;
    if (!bv_result_since || bv_result_since > time) bv_result_since = time;
    alpha = 1 - BV_HudFade(bv_result_since, 0.4);
    home = getstatf(BV_STAT_HOME_SCORE); away = getstatf(BV_STAT_AWAY_SCORE);
    title = "Red wins."; if (home > away) title = "You win.";
    score = strcat("Blue ", ftos(home), " ~ ", ftos(away), " Red");
    width = BV_GlyphsWidth(title, 34, BV_FACE_TITLE) + 56;
    if (width < 184) width = 184;
    x = viewport_x * 0.5;
    y = viewport_y * 0.16 + (1 - alpha) * 6;
    BV_HudSurface(x - width * 0.5, y, width, 95, alpha);
    BV_HudLine(x, y + 39, title, 34, BV_FACE_TITLE, '1 1 1', alpha, width);
    BV_HudLine(x, y + 61, score, 13, BV_FACE_BOLD, '1 0.78 0.24', alpha, width);
    BV_HudLine(x, y + 81, "Esc to play again", 10.5, BV_FACE_TEXT, BV_UI_MUTED, alpha, width);
};

float bv_cue_since, bv_cue_seen, bv_cue_alpha, bv_cue_width, bv_cue_height;
string bv_cue_label;
vector bv_cue_color;

void(vector viewport) BV_HudCue =
{
    local float match, phase, state, locked, receiving, reach, serving, assisted;
    local float age, result, kind, note, width, height, x, y, row, charge, alpha;
    local vector color;
    local string label, instruction, values, forecast;
    match = getstatf(BV_STAT_MATCH);
    phase = getstatf(BV_STAT_PHASE);
    state = getstatf(BV_STAT_STATE);
    locked = getstatf(BV_STAT_AIM_LOCKED);
    receiving = getstatf(BV_STAT_RECEIVING);
    reach = getstatf(BV_STAT_REACH);
    serving = getstatf(BV_STAT_SERVING);
    assisted = getstatf(BV_STAT_ASSISTED);
    age = getstatf(BV_STAT_FEEDBACK_AGE);
    result = getstatf(BV_STAT_RESULT);
    kind = getstatf(BV_STAT_KIND);
    if (match && phase == BV_MATCH_OVER) { bv_cue_width = 0; BV_HudResult(viewport); return; }
    bv_result_since = 0;
    color = BV_UI_TEXT;
    alpha = 1;
    label = instruction = values = forecast = "";
    // Ordinary rallies need no instruction card. Coaching is a separate opt-in.
    if (autocvar_bv_coaching)
    {
        label = "Prepare your shot";
        instruction = "Hold LMB to pass or RMB to set.";
        if (match)
        {
            label = "Cover your partner";
            instruction = "Move into space and watch the ball.";
            if (getstatf(BV_STAT_HINT) == BV_HINT_RECEIVE)
            { label = "Receive"; instruction = "Aim toward your blue partner."; }
            if (getstatf(BV_STAT_HINT) == BV_HINT_SET)
            { label = "Set your partner"; instruction = "Hold RMB. Lift toward your partner."; }
            if (getstatf(BV_STAT_HINT) == BV_HINT_ATTACK)
            { label = "Attack"; instruction = "Jump + LMB to spike. RMB to roll."; }
            if (getstatf(BV_STAT_HINT) == BV_HINT_BLOCK)
            { label = "Block the attack"; instruction = "Near net: hold RMB, then jump."; }
        }
    }
    if (state == BV_HELD)
    {
        label = "Your serve";
        instruction = "Hold LMB to toss. Release near the top.";
        if (getstatf(BV_STAT_SERVE_STYLE) == BV_TOPSPIN_SERVE) label = "Jump serve";
        if (getstatf(BV_STAT_SERVE_STYLE) == BV_JUMP_FLOAT)
        { label = "Jump float"; instruction = "Hold LMB, hop with Space, release at the top."; }
    }
    if (!match && state == BV_DEAD && getstatf(BV_STAT_FEED_DELAY) <= 0)
    { label = "Ready for another?"; instruction = "R to serve. T to feed a ball."; }
    if (locked)
    {
        label = "Track the ball";
        instruction = "Aim saved. Shift + look to adjust.";
        color = BV_UI_GOLD;
        if (receiving)
        { label = "Meet the ball"; instruction = "Release as it reaches your hands."; }
        if (assisted)
        { label = "Hold for contact"; instruction = "Move into the ball. Keep holding."; }
    }
    if (reach && locked)
    {
        label = "Release to hit";
        color = BV_UI_GOOD;
        if (assisted) label = "Hold for contact";
        if (serving && getstatf(BV_STAT_TIMING) >= 0.9) label = "Release now";
    }
    if (!autocvar_bv_coaching) instruction = "";
    // Practice feedback shares the same slot as the action cue. It never
    // creates a second card across the flight of the ball or the net.
    if (!match && !locked && state != BV_HELD && age < 2.4 && (result || kind))
    {
        alpha = BV_Clamp((2.4 - age) / 0.45, 0, 1);
        label = "Clean contact";
        color = BV_UI_GOOD;
        instruction = "";
        if (getstatf(BV_STAT_QUALITY) < 0.9)
        {
            label = "Reaching contact";
            color = BV_UI_GOLD;
            if (getstatf(BV_STAT_QUALITY) < 0.7) label = "Glancing contact";
            if (autocvar_bv_coaching)
            {
                instruction = "Prepare early and meet the ball.";
                note = getstatf(BV_STAT_CONTACT_NOTE);
                if (note == BV_NOTE_REACH) instruction = "Move your hands under the ball.";
                if (note == BV_NOTE_FOOTING) instruction = "Get into position. Plant your feet.";
                if (note == BV_NOTE_DIVE) instruction = "Dig saved. Recover your feet.";
                if (note == BV_NOTE_TIMING) instruction = "Strike near the top of the toss.";
                if (note == BV_NOTE_EARLY) instruction = "Early. Wait for it to reach your hands.";
                if (note == BV_NOTE_LATE) instruction = "Late. Read the ball earlier.";
                if (note == BV_NOTE_PLATFORM) instruction = "Turn your platform into the ball.";
                if (note == BV_NOTE_ASSIST) instruction = "Release manually for more control.";
            }
        }
        if (result)
        {
            label = BV_ResultLabel(result);
            color = BV_ResultColor(result);
            if (autocvar_bv_coaching)
            {
                instruction = "Keep it inside the court.";
                if (result == BV_RESULT_TARGET) instruction = "Good placement.";
                if (result == BV_RESULT_OUT) instruction = "Try less power or a shorter placement.";
                if (result == BV_RESULT_OWN) instruction = "Set again or clear the net.";
                if (result == BV_RESULT_ANTENNA) instruction = "Keep it inside the antennas.";
                if (result == BV_RESULT_MISS) instruction = "Release as it reaches your hands.";
                if (result == BV_RESULT_NET || result == BV_RESULT_UNDER) instruction = "Add arc or raise your contact.";
            }
        }
        if (autocvar_bv_shot_details && kind)
            values = strcat(BV_ShotName(kind), "  `  ", BV_Decimal(getstatf(BV_STAT_SPEED)), " m/s");
    }
    if (match && phase == BV_MATCH_POINT)
    {
        label = BV_PointLabel(getstatf(BV_STAT_POINT_REASON));
        if (!bv_change_reported && cvar("bv_matchtest") && label == "Change ends")
        {
            bv_change_reported = TRUE;
            dprint("BEACH MATCH HUD change-ends\n");
        }
        instruction = "";
        color = BV_UI_TEXT;
    }
    if (locked && autocvar_bv_shot_details)
    {
        values = strcat("Arc ", ftos(BV_Round(getstatf(BV_STAT_ARC) * 100)), "  `  ",
            BV_SideLabel(getstatf(BV_STAT_SIDE)), "  `  ", BV_TopLabel(getstatf(BV_STAT_TOP)), "  `  ",
            BV_DepthLabel(getstatf(BV_STAT_DEPTH)));
        if (receiving)
            values = strcat("Arc ", ftos(BV_Round(getstatf(BV_STAT_ARC) * 100)),
                "  `  Cushion ", ftos(BV_Round((getstatf(BV_STAT_DEPTH) + 1) * 50)), "%");
        if (getstatf(BV_STAT_OVERLAYS) && getstatf(BV_STAT_PREVIEW_RESULT))
            forecast = strcat(BV_ResultLabel(getstatf(BV_STAT_PREVIEW_RESULT)), "  `  ",
                BV_Decimal(getstatf(BV_STAT_PREVIEW_RANGE)), " m  `  Apex ",
                BV_Decimal(getstatf(BV_STAT_PREVIEW_HEIGHT)), " m");
    }
    if (bv_cue_since > time) bv_cue_since = 0;
    x = viewport_x * 0.5;
    if (label == "")
    {
        // The last card leaves as gently as it came.
        bv_cue_since = time;
        alpha = bv_cue_alpha * BV_HudFade(bv_cue_seen, 0.22);
        if (!bv_cue_width || alpha <= 0) return;
        y = viewport_y - bv_cue_height - 12;
        BV_HudSurface(x - bv_cue_width * 0.5, y, bv_cue_width, bv_cue_height, alpha);
        BV_HudLine(x, y + 18.6, bv_cue_label, 13, BV_FACE_BOLD, bv_cue_color, alpha, bv_cue_width);
        return;
    }
    alpha = alpha * BV_Clamp((time - bv_cue_since) * 7, 0, 1);
    width = BV_GlyphsWidth(label, 13, BV_FACE_BOLD);
    // One width for the whole swing, so the card holds still as its words change.
    if (locked) width = BV_Clamp(width, 126, 400);
    width = BV_Clamp(BV_GlyphsWidth(instruction, 10.5, BV_FACE_TEXT), width, 400);
    width = BV_Clamp(BV_GlyphsWidth(values, 10.5, BV_FACE_TEXT), width, 400);
    width = BV_Clamp(BV_GlyphsWidth(forecast, 10.5, BV_FACE_TEXT), width, 400);
    width = BV_Clamp(width + 28, 0, viewport_x - 24);
    height = 28;
    if (instruction != "") height = height + 15;
    if (values != "") height = height + 15;
    if (forecast != "") height = height + 15;
    if (locked) height = height + 8;
    y = viewport_y - height - 12;
    bv_cue_seen = time; bv_cue_alpha = alpha; bv_cue_label = label; bv_cue_color = color;
    bv_cue_width = width; bv_cue_height = height;
    BV_HudSurface(x - width * 0.5, y, width, height, alpha);
    width = width - 28;
    row = y + 18.6;
    BV_HudLine(x, row, label, 13, BV_FACE_BOLD, color, alpha, width);
    if (instruction != "")
    { row = row + 15; BV_HudLine(x, row, instruction, 10.5, BV_FACE_TEXT, BV_UI_MUTED, alpha, width); }
    if (values != "")
    { row = row + 15; BV_HudLine(x, row, values, 10.5, BV_FACE_TEXT, BV_UI_MUTED, alpha, width); }
    if (forecast != "")
    { row = row + 15; BV_HudLine(x, row, forecast, 10.5, BV_FACE_TEXT, BV_UI_MUTED, alpha, width); }
    if (locked)
    {
        charge = BV_Clamp(getstatf(BV_STAT_CHARGE), 0, 1);
        if (receiving) charge = BV_Clamp(getstatf(BV_STAT_TIMING), 0, 1);
        x = x - width * 0.5;
        BV_RoundBox(x, y + height - 11, width, 3, 1.5, '1 1 1', 0.2 * alpha);
        if (charge > 0) BV_RoundBox(x, y + height - 11, BV_Clamp(width * charge, 3, width), 3, 1.5, color, alpha);
    }
};

void(vector viewport) BV_HudMap =
{
    local float x, match, preview;
    local vector line;
    if (!autocvar_bv_court_map || viewport_x < 320 || viewport_y < 220) return;
    x = viewport_x - 132;
    match = getstatf(BV_STAT_MATCH);
    preview = getstatf(BV_STAT_PREVIEW_RESULT);
    BV_HudSurface(x, 12, 120, 72, 1);
    line = '0.55 0.63 0.71';
    BV_Box(x + 12, 24, 96, 48, '1 1 1', 0.07);
    if (!match) BV_MapTargets(x, 10);
    BV_Box(x + 12, 24, 96, 0.5, line, 1);
    BV_Box(x + 12, 71.5, 96, 0.5, line, 1);
    BV_Box(x + 12, 24, 0.5, 48, line, 1);
    BV_Box(x + 107.5, 24, 0.5, 48, line, 1);
    BV_Box(x + 59.5, 21, 1, 54, BV_UI_TEXT, 1);
    if (preview && getstatf(BV_STAT_OVERLAYS)) BV_MapPoint(x, 10, BV_STAT_PREVIEW, BV_ResultColor(preview), 7, TRUE);
    if (match)
    {
        BV_MapPoint(x, 10, BV_STAT_PARTNER, '0.49 0.76 1', 5, FALSE);
        BV_MapPoint(x, 10, BV_STAT_OPPONENT1, BV_UI_OPPONENT, 5, FALSE);
        BV_MapPoint(x, 10, BV_STAT_OPPONENT2, BV_UI_OPPONENT, 5, FALSE);
    }
    BV_MapPoint(x, 10, BV_STAT_PLAYER, BV_UI_TEXT, 5, FALSE);
    BV_MapPoint(x, 10, BV_STAT_BALL, BV_UI_GOLD, 4, FALSE);
};

void(vector viewport, float locked, float reach) BV_HudReticle =
{
    local float x, y;
    local vector color;
    color = BV_UI_TEXT;
    if (locked) color = BV_UI_GOLD;
    if (reach) color = BV_UI_GOOD;
    x = viewport_x * 0.5;
    y = viewport_y * 0.5;
    // A soft dark halo keeps the point visible over cloud and sand.
    BV_Disc(x, y, 4.6, '0 0.03 0.08', 0.32);
    BV_Disc(x, y, 2.6, color, 1);
    if (locked)
    {
        BV_RoundBox(x - 7, y - 1, 3, 2, 1, color, 0.75);
        BV_RoundBox(x + 4, y - 1, 3, 2, 1, color, 0.75);
        BV_RoundBox(x - 1, y - 7, 2, 3, 1, color, 0.75);
        BV_RoundBox(x - 1, y + 4, 2, 3, 1, color, 0.75);
    }
};

void(vector virtual_size, float showscores) CSQC_DrawHud =
{
    local float help, preview, result, age, reach, locked, serving, timing;
    local float match, phase, receiving;
    local vector physical;
    bv_ui_shift = '0 0 0';
    BV_MenuTestFrame();
    if (BV_MenuDraw(virtual_size)) return;
    physical = virtual_size;
    if ((cvar("bv_netview") > 0 && cvar("bv_netview") != 6) || cvar("bv_handview") || cvar("bv_modelview"))
    {
        BV_VisualCapture();
        return;
    }
    // Cap the size on small windows and large engine HUD scales. The help
    // overlay shares the transform so it still fits when explicitly opened.
    bv_ui_scale = BV_Clamp(virtual_size_y / 240, 0.1, 1);
    bv_ui_scale = BV_Clamp(virtual_size_x / 360, 0.1, bv_ui_scale);
    if (checkbuiltin(getproperty)) physical = getproperty(205);
    bv_ui_density = 1;
    if (physical_y > 0) bv_ui_density = physical_y / virtual_size_y;
    virtual_size = virtual_size / bv_ui_scale;
    reach = getstatf(BV_STAT_REACH);
    locked = getstatf(BV_STAT_AIM_LOCKED);
    serving = getstatf(BV_STAT_SERVING);
    timing = getstatf(BV_STAT_TIMING);
    match = getstatf(BV_STAT_MATCH);
    phase = getstatf(BV_STAT_PHASE);
    receiving = getstatf(BV_STAT_RECEIVING);
    preview = getstatf(BV_STAT_PREVIEW_RESULT);
    result = getstatf(BV_STAT_RESULT);
    age = getstatf(BV_STAT_FEEDBACK_AGE);
    // The controls sheet replaces the HUD; a live match keeps its score.
    help = FALSE;
    if (showscores || cvar("bv_help")) help = TRUE;
    if (help) BV_Help(virtual_size * bv_ui_scale);
    if (!help || match) BV_HudScore(virtual_size);
    if (!help)
    {
        BV_HudMap(virtual_size);
        BV_HudCue(virtual_size);
        if (!match || phase != BV_MATCH_OVER) BV_HudReticle(virtual_size, locked, reach);
    }
    bv_ui_scale = 1;
    if (match)
    {
        if (!bv_match_hud_reported && cvar("bv_matchtest"))
        {
            bv_match_hud_reported = TRUE;
            dprint("BEACH MATCH HUD score-and-guidance\n");
        }
        if (phase == BV_MATCH_POINT && getstatf(BV_STAT_POINT_REASON) > 0 &&
            !bv_match_point_reported && cvar("bv_matchtest"))
        {
            bv_match_point_reported = TRUE;
            dprint("BEACH MATCH HUD point-reason\n");
        }
    }
    BV_VisualCapture();
    if (cvar("bv_netview") == 6 && getstatf(BV_STAT_RESULT) == BV_RESULT_ANTENNA && !bv_net_hud_reported)
    {
        bv_net_hud_reported = TRUE;
        dprint("BEACH NET HUD antenna-feedback\n");
    }
    if (cvar("bv_playtest") && getstatf(BV_STAT_KIND) == BV_SERVE && !bv_play_hud_reported)
    {
        bv_play_hud_reported = TRUE;
        dprint("BEACH PLAY HUD serve\n");
    }
    if (cvar("bv_playtest") && reach && !bv_play_reach_reported)
    {
        bv_play_reach_reported = TRUE;
        dprint("BEACH PLAY HUD reach\n");
    }
    if (cvar("bv_playtest") && preview && !bv_play_preview_reported)
    {
        bv_play_preview_reported = TRUE;
        dprint("BEACH PLAY HUD preview\n");
    }
    if (cvar("bv_playtest") && serving && timing > 0.9 && !bv_play_timing_reported)
    {
        bv_play_timing_reported = TRUE;
        dprint("BEACH PLAY HUD timing\n");
    }
    if (cvar("bv_playtest") && getstatf(BV_STAT_KIND) == BV_SERVE && age < 0.5 &&
        !bv_play_quality_reported)
    {
        if (cvar("bv_playtest") == 4)
        {
            if (getstatf(BV_STAT_QUALITY) < 0.8 &&
                getstatf(BV_STAT_CONTACT_NOTE) == BV_NOTE_TIMING)
            {
                bv_play_quality_reported = TRUE;
                dprint("BEACH PLAY HUD quality\n");
            }
        }
        else if (getstatf(BV_STAT_QUALITY) > 0.8)
        {
            bv_play_quality_reported = TRUE;
            dprint("BEACH PLAY HUD quality\n");
        }
    }
    if (cvar("bv_receivetest") && receiving && locked && !bv_receive_hud_reported)
    {
        bv_receive_hud_reported = TRUE;
        dprint("BEACH RECEIVE HUD timing-and-cushion\n");
    }
};

void(float api_level, string engine_name, float engine_version) CSQC_Init =
{
    bv_ui_rounded = checkbuiltin(drawroundedrect);
    if (checkbuiltin(loadfont))
    {
        drawfont = loadfont("beach", "gfx/bv_hud.tga", "8", 1);
        if (checkbuiltin(drawsubpic))
            bv_ui_font = loadfont("beach-ui", BV_FontAtlas(BV_FACE_TEXT, 30), "32", 2);
    }
    if (drawfont) dprint("BEACH HUD FONT custom\n");
    if (bv_ui_rounded) dprint("BEACH HUD ROUNDED native\n");
    dprint("BEACH CSQC INIT\n");
    BV_MenuInit();
};
