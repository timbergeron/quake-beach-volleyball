// SPDX-License-Identifier: GPL-2.0-or-later
// Copyright (C) 2026 timbergeron
// A root owns pages, keyboard focus, pointer capture, and the cursor lifetime.
// Input conventions follow FTE/menusys; the widgets and artwork are original.
float bv_menu_open, bv_menu_page, bv_menu_focus, bv_menu_count;
float bv_menu_pointer, bv_menu_pressed, bv_menu_drag, bv_menu_release;
float bv_menu_shift, bv_menu_started, bv_menu_alpha, bv_menu_request;
float bv_menu_return, bv_menu_sheet, bv_menu_closed, bv_menu_hint;
float bv_menu_welcome;
float bv_menu_in_session, bv_menu_settings_page;
float bv_menu_gamepad, bv_menu_visits_recorded;
float bv_menu_mouse_valid;
vector bv_menu_stick;
float bv_menu_stick_key, bv_menu_stick_repeat;
void(float key) BV_MenuMoveFocus;
var float autocvar_bv_menu_visits = 0;
var float autocvar_bv_matches_started = 0;
float bv_menu_page_focus[4];
float bv_menu_option_pending[2], bv_menu_option_value[2], bv_menu_option_until[2];
var float bv_menu_scale = 1;
var float autocvar_bv_menu_auto = 1;
vector bv_menu_mouse, bv_menu_viewport;
float bv_menu_x[24], bv_menu_y[24], bv_menu_w[24], bv_menu_h[24];
float bv_menu_action[24], bv_menu_value[24];
float bv_menu_track_x[24], bv_menu_track_w[24];

const float BV_MENU_PAGE = 1;
const float BV_MENU_PLAY = 2;
const float BV_MENU_CLOSE = 3;
const float BV_MENU_ENGINE = 4;
const float BV_MENU_QUIT = 5;
const float BV_MENU_ACCEPT = 6;
const float BV_MENU_BACK = 7;
const float BV_MENU_POINTS = 8;
const float BV_MENU_SETTING = 9;
const float BV_MENU_CATEGORY = 10;
const float BV_MENU_HELP = 11;
const float BV_MENU_HUD = 12;
const float BV_MENU_START_NEW = 13;
const float BV_MENU_NEW_SETUP = 14;

// White type over the live court, and one warm colour for the thing to press.
const vector BV_MENU_WHITE = '1 1 1';
const vector BV_MENU_SOFT = '0.76 0.82 0.88';
const vector BV_MENU_INK = '0.05 0.08 0.12';
const vector BV_MENU_SUN = '1 0.78 0.24';
const vector BV_MENU_CORAL = '1 0.45 0.4';
const vector BV_MENU_SHADE = '0.008 0.045 0.095';

// Canvas units. One column on one margin carries every page, in four text
// sizes: 13 for detail, 15 for labels, 17 to lead, and 20 for a destination.
const float BV_MENU_COLUMN = 480;
const float BV_MENU_FOOTER = 566;
float bv_menu_left;

// Motion follows the real clock and never moves a hit region.
float bv_menu_step, bv_menu_last, bv_menu_page_at, bv_menu_ball, bv_menu_reach;
float bv_menu_glow[24], bv_menu_knob[9];

void(float page) BV_MenuPage =
{
    if (bv_menu_page < 4 && bv_menu_count > 0 && bv_menu_focus >= 4)
        bv_menu_page_focus[bv_menu_page] = bv_menu_focus;
    bv_menu_page = page;
    bv_menu_count = 0;
    bv_menu_focus = 4;
    if (page == 3) bv_menu_focus = 7;
    if (page < 4)
        if (bv_menu_page_focus[page] >= 0) bv_menu_focus = bv_menu_page_focus[page];
    if (page == 0) bv_menu_focus = 4;
    if (page >= 4) bv_menu_focus = 0;
    // Only a dialog that ends something starts on Cancel.
    if (page == 6) bv_menu_focus = 1;
    bv_menu_page_at = gettime();
    bv_menu_last = 0;
    // A stationary pointer must not steal the new page's keyboard focus.
    bv_menu_pointer = FALSE;
    bv_menu_pressed = -1;
    bv_menu_drag = -1;
};

void(float enabled) BV_MenuSetOpen =
{
    if (bv_menu_open == enabled) return;
    bv_menu_open = enabled;
    setcursormode(enabled);
    sendevent("BeachMenu", "f", enabled);
    bv_menu_pressed = -1;
    bv_menu_drag = -1;
    if (enabled)
    {
        bv_menu_started = gettime();
        bv_menu_pointer = FALSE;
        bv_menu_mouse_valid = FALSE;
        bv_menu_stick = '0 0 0'; bv_menu_stick_key = 0;
        bv_menu_shift = FALSE;
        BV_MenuPage(0);
        bv_menu_focus = 4;
        if (bv_menu_sheet && cvar("bv_help")) BV_MenuPage(bv_menu_sheet - 1);
        bv_menu_sheet = 0;
        cvar_set("bv_help", "0");
        // Release commands that were held before opening; consumed key-ups
        // must never leave a player running, charging, or spinning a shot.
        localcmd("-forward\n-back\n-moveleft\n-moveright\n-attack\n-button3\n-button4\n-button5\n-button7\n-button8\n-jump\n-showscores\n");
    }
    else
    {
        bv_menu_in_session = TRUE;
        bv_menu_closed = gettime();
    }
};

float(float x, float y, float width, float height) BV_MenuContains =
{
    return bv_menu_mouse_x >= x && bv_menu_mouse_x < x + width &&
           bv_menu_mouse_y >= y && bv_menu_mouse_y < y + height;
};

float() BV_MenuHit =
{
    local float i;
    for (i = 0; i < bv_menu_count; i = i + 1)
        if (BV_MenuContains(bv_menu_x[i], bv_menu_y[i], bv_menu_w[i], bv_menu_h[i])) return i;
    return -1;
};

float(float x, float y, float width, float height, float action, float value) BV_MenuWidget =
{
    local float i;
    i = bv_menu_count;
    if (i >= 24) return 23;
    bv_menu_x[i] = x; bv_menu_y[i] = y;
    bv_menu_w[i] = width; bv_menu_h[i] = height;
    bv_menu_action[i] = action; bv_menu_value[i] = value;
    bv_menu_track_x[i] = 0; bv_menu_track_w[i] = 0;
    bv_menu_count = i + 1;
    return i;
};

// The fixtures check settled frames, so motion lands immediately for them.
float(float value, float target, float rate) BV_MenuApproach =
{
    if (!bv_menu_last || cvar("bv_menutest")) return target;
    return value + (target - value) * BV_Clamp(bv_menu_step * rate, 0, 1);
};

// Type that starts on the margin aligns by its ink, not its side bearing.
float(float x, string text, float em, float face) BV_MenuEdge =
{
    if (x != bv_menu_left) return x;
    return x - BV_GlyphBearing(face, str2chr(text, 0)) * em;
};

void(float x, float baseline, string text, float em, vector color, float width) BV_MenuText =
{
    BV_Glyphs(BV_MenuEdge(x, text, em, BV_FACE_TEXT), baseline, text, em, BV_FACE_TEXT, color, bv_menu_alpha, width);
};

void(float x, float baseline, string text, float em, vector color, float width) BV_MenuStrong =
{
    BV_Glyphs(BV_MenuEdge(x, text, em, BV_FACE_BOLD), baseline, text, em, BV_FACE_BOLD, color, bv_menu_alpha, width);
};

void(float baseline, string title, float em, string subtitle) BV_MenuTitle =
{
    BV_Glyphs(BV_MenuEdge(bv_menu_left, title, em, BV_FACE_TITLE), baseline, title, em,
        BV_FACE_TITLE, BV_MENU_WHITE, bv_menu_alpha, 640);
    if (subtitle != "") BV_MenuText(bv_menu_left, baseline + 20 + em * 0.25, subtitle, 17, BV_MENU_SOFT, 560);
};

// A hairline is exactly one physical pixel at every window size.
void(float x, float y, float width, float strength) BV_MenuRule =
{
    local float pixels;
    pixels = bv_ui_scale * bv_ui_density;
    BV_Box(x, BV_Round((y + bv_ui_shift_y) * pixels) / pixels - bv_ui_shift_y, width, 1 / pixels,
        BV_MENU_WHITE, bv_menu_alpha * 0.16 * strength);
};

// One soft spot in nine slices: a shadow or a light that fits any control.
void(float x, float y, float width, float height, float reach, vector color, float alpha) BV_MenuSoft =
{
    local vector position, size, source, extent;
    local float column, row;
    if (alpha <= 0) return;
    x = x - reach + bv_ui_shift_x; y = y - reach + bv_ui_shift_y;
    width = width + reach * 2; height = height + reach * 2;
    reach = height * 0.5; if (reach > 44) reach = 44;
    position = '0 0 0'; size = '0 0 0'; source = '0 0 0'; extent = '0 0 0';
    for (row = 0; row < 3; row = row + 1)
    {
        position_y = y; size_y = reach; source_y = 0.02; extent_y = 0.48;
        if (row == 1) { position_y = y + reach; size_y = height - reach * 2; source_y = 0.5; extent_y = 0; }
        if (row == 2) { position_y = y + height - reach; source_y = 0.5; }
        if (size_y <= 0) continue;
        for (column = 0; column < 3; column = column + 1)
        {
            position_x = x; size_x = reach; source_x = 0.02; extent_x = 0.48;
            if (column == 1) { position_x = x + reach; size_x = width - reach * 2; source_x = 0.5; extent_x = 0; }
            if (column == 2) { position_x = x + width - reach; source_x = 0.5; }
            if (size_x > 0) drawsubpic(position * bv_ui_scale, size * bv_ui_scale, "gfx/bv_menu_soft.tga",
                source, extent, color, alpha * bv_menu_alpha, 0);
        }
    }
};

// Keyboard and controller focus lifts a control to solid white. The pointer
// already shows where it is, so hovering only brightens the glass.
float(float index) BV_MenuGlow =
{
    local float target;
    target = 0;
    if (index == bv_menu_focus)
    {
        target = 1;
        if (bv_menu_pointer) target = 0.2;
    }
    bv_menu_glow[index] = BV_MenuApproach(bv_menu_glow[index], target, 18);
    return bv_menu_glow[index];
};

vector(vector rest, float glow) BV_MenuInk =
{
    glow = BV_Clamp((glow - 0.3) * 2.5, 0, 1);
    return rest + (BV_MENU_INK - rest) * glow;
};

// Focus raises a control toward the player; pressing sets it back down.
float(float index, float glow) BV_MenuLift =
{
    if (bv_menu_pressed == index) return -1;
    return glow * 2;
};

void(float index, float x, float y, float width, float height, float radius, float rest, float glow) BV_MenuGlass =
{
    local float lift;
    lift = 0;
    if (rest > 0) lift = BV_MenuLift(index, glow);
    if (lift > 1) BV_MenuSoft(x, y + 6, width, height, 18, '0 0.01 0.03', 0.5 * glow);
    rest = rest + (0.97 - rest) * glow;
    if (bv_menu_pressed == index) rest = rest * 0.8;
    BV_RoundBox(x - lift, y - lift, width + lift * 2, height + lift * 2, radius + lift, BV_MENU_WHITE, bv_menu_alpha * rest);
};

// Buttons: 1 is the page's one primary action, -1 ends something, 0 is glass.
void(float x, float y, float width, float height, string title,
    float action, float value, float kind) BV_MenuButton =
{
    local float i, glow, lift;
    local vector fill, text;
    i = BV_MenuWidget(x, y, width, height, action, value);
    glow = BV_MenuGlow(i);
    if (kind > 0)
    {
        // The primary action gives off light instead of changing colour.
        lift = BV_MenuLift(i, glow);
        BV_MenuSoft(x, y, width, height, 30, BV_MENU_SUN, 0.34 * glow);
        fill = BV_MENU_SUN + ('1 0.88 0.56' - BV_MENU_SUN) * BV_Clamp(glow, 0, 0.5);
        if (bv_menu_pressed == i) fill = BV_MENU_SUN * 0.88;
        BV_RoundBox(x - lift, y - lift, width + lift * 2, height + lift * 2, height * 0.5 + lift, fill, bv_menu_alpha);
        text = BV_MENU_INK;
    }
    else
    {
        BV_MenuGlass(i, x, y, width, height, height * 0.5, 0.16, glow);
        text = BV_MENU_WHITE;
        if (kind < 0) text = BV_MENU_CORAL;
        if (kind < 0) text = text + ('0.76 0.12 0.1' - text) * BV_Clamp((glow - 0.3) * 2.5, 0, 1);
        else text = BV_MenuInk(text, glow);
    }
    BV_MenuStrong(x + (width - BV_GlyphsWidth(title, 17, BV_FACE_BOLD)) * 0.5,
        y + height * 0.5 + 6.2, title, 17, text, width - 16);
};

// A quiet text action. Its label, not its padding, sits on the margin.
float(float x, float y, string title, float em, float action, float value) BV_MenuLink =
{
    local float i, glow, width;
    local vector color;
    width = BV_GlyphsWidth(title, em, BV_FACE_TEXT) + 28;
    i = BV_MenuWidget(x - 14, y, width, 34, action, value);
    glow = BV_MenuGlow(i);
    BV_MenuGlass(i, x - 14, y, width, 34, 17, 0, glow);
    color = BV_MENU_SOFT + (BV_MENU_WHITE - BV_MENU_SOFT) * BV_Clamp(glow * 5, 0, 1);
    BV_MenuText(x, y + 17 + em * 0.364, title, em, BV_MenuInk(color, glow), width);
    return x + width + 2;
};

// Page names. A small ball rolls beneath the current one.
void(float x, float y) BV_MenuTabs =
{
    local float i, page, glow, width, target;
    local string label;
    local vector color;
    target = 0;
    for (page = 0; page < 4; page = page + 1)
    {
        label = "Play"; if (page == 1) label = "Practice"; if (page == 2) label = "Learn"; if (page == 3) label = "Settings";
        width = BV_GlyphsWidth(label, 15, BV_FACE_BOLD) + 28;
        i = BV_MenuWidget(x, y, width, 34, BV_MENU_PAGE, page);
        glow = BV_MenuGlow(i);
        BV_MenuGlass(i, x, y, width, 34, 17, 0, glow);
        color = BV_MENU_SOFT;
        if (page == bv_menu_page) { color = BV_MENU_WHITE; target = x + width * 0.5; }
        BV_MenuStrong(x + 14, y + 22.5, label, 15, BV_MenuInk(color, glow), width);
        x = x + width + 4;
    }
    if (!bv_menu_ball) bv_menu_ball = target;
    bv_menu_ball = BV_MenuApproach(bv_menu_ball, target, 14);
    BV_Disc(bv_menu_ball, y + 42, 7, BV_MENU_SUN, bv_menu_alpha);
};

// Equal choices in one glass track; the chosen one is the raised segment.
void(float x, float y, float width, string title, float action, float value, float selected) BV_MenuSegment =
{
    local float i, glow;
    local vector color;
    i = BV_MenuWidget(x, y, width, 36, action, value);
    glow = BV_MenuGlow(i);
    BV_MenuGlass(i, x + 3, y + 3, width - 6, 30, 15, selected * 0.24, glow);
    color = BV_MENU_SOFT;
    if (selected) color = BV_MENU_WHITE;
    BV_MenuStrong(x + (width - BV_GlyphsWidth(title, 15, BV_FACE_BOLD)) * 0.5, y + 23.5,
        title, 15, BV_MenuInk(color, glow), width - 8);
};

float(float setting) BV_MenuSettingToggle =
{
    return setting <= 2 || setting >= 6;
};

float(float setting) BV_MenuSettingValue =
{
    local float actual;
    if (setting <= 1)
    {
        actual = getstatf(BV_STAT_ASSISTED);
        if (setting == 1) actual = getstatf(BV_STAT_OVERLAYS);
        if (bv_menu_option_pending[setting])
        {
            if (actual == bv_menu_option_value[setting] || gettime() > bv_menu_option_until[setting])
                bv_menu_option_pending[setting] = FALSE;
            else return bv_menu_option_value[setting];
        }
        return actual;
    }
    if (setting == 2) return cvar("bv_contact_kick") > 0;
    if (setting == 3) return cvar("volume");
    if (setting == 4) return cvar("sensitivity");
    if (setting == 6) return autocvar_bv_court_map != 0;
    if (setting == 7) return autocvar_bv_coaching != 0;
    if (setting == 8) return autocvar_bv_shot_details != 0;
    return cvar("fov");
};

void(float setting, float value) BV_MenuSettingSet =
{
    local string name;
    if (setting == 0 || setting == 1)
    {
        value = value != 0;
        bv_menu_option_value[setting] = value;
        bv_menu_option_pending[setting] = TRUE;
        bv_menu_option_until[setting] = gettime() + 2;
        sendevent("BeachOption", "ff", setting, value);
    }
    if (setting == 2)
    {
        cvar_set("bv_contact_kick", ftos(value));
        localcmd(strcat("seta bv_contact_kick ", ftos(value), "\n"));
    }
    if (setting == 3) cvar_set("volume", ftos(BV_Clamp(value, 0, 1)));
    if (setting == 4) cvar_set("sensitivity", ftos(BV_Clamp(value, 0.5, 10)));
    if (setting == 5) cvar_set("fov", ftos(BV_Clamp(value, 80, 120)));
    name = "";
    if (setting == 6) name = "bv_court_map";
    if (setting == 7) name = "bv_coaching";
    if (setting == 8) name = "bv_shot_details";
    if (name != "")
    {
        value = value != 0;
        cvar_set(name, ftos(value));
        localcmd(strcat("seta ", name, " ", ftos(value), "\n"));
    }
};

void(float setting, float direction) BV_MenuAdjust =
{
    local float value;
    value = BV_MenuSettingValue(setting);
    if (BV_MenuSettingToggle(setting)) value = !value;
    if (setting == 3) value = value + direction * 0.1;
    if (setting == 4) value = value + direction * 0.5;
    if (setting == 5) value = value + direction * 5;
    BV_MenuSettingSet(setting, value);
};

void(float index) BV_MenuSlide =
{
    local float value, setting;
    if (index < 0 || index >= bv_menu_count) return;
    if (bv_menu_track_w[index] <= 0) return;
    setting = bv_menu_value[index];
    value = BV_Clamp((bv_menu_mouse_x - bv_menu_track_x[index]) / bv_menu_track_w[index], 0, 1);
    if (setting == 3) value = BV_Round(value * 10) / 10;
    if (setting == 4) value = BV_Round((0.5 + value * 9.5) * 2) / 2;
    if (setting == 5) value = BV_Round((80 + value * 40) / 5) * 5;
    BV_MenuSettingSet(setting, value);
};

void(float impulse) BV_MenuLaunch =
{
    if (impulse == 34)
    {
        cvar_set("bv_matches_started", ftos(autocvar_bv_matches_started + 1));
        localcmd(strcat("seta bv_matches_started ", ftos(autocvar_bv_matches_started), "\n"));
    }
    BV_MenuSetOpen(FALSE);
    localcmd(strcat("impulse ", ftos(impulse), "\n"));
};

void(float index, float direction) BV_MenuActivate =
{
    local float action, value;
    if (index < 0 || index >= bv_menu_count) return;
    action = bv_menu_action[index]; value = bv_menu_value[index];
    if (action == BV_MENU_PAGE) BV_MenuPage(value);
    if (action == BV_MENU_PLAY)
    {
        if (getstatf(BV_STAT_MATCH) && getstatf(BV_STAT_PHASE) != BV_MATCH_OVER)
        {
            bv_menu_request = value;
            bv_menu_return = bv_menu_page;
            BV_MenuPage(4);
        }
        else BV_MenuLaunch(value);
    }
    if (action == BV_MENU_NEW_SETUP)
    {
        // The active match keeps its own rules; length belongs to a new match.
        bv_menu_request = 34;
        bv_menu_return = 0;
        BV_MenuPage(6);
    }
    if (action == BV_MENU_START_NEW)
    {
        bv_menu_request = 34;
        if (getstatf(BV_STAT_MATCH) && getstatf(BV_STAT_PHASE) != BV_MATCH_OVER)
            BV_MenuPage(4);
        else BV_MenuLaunch(34);
    }
    if (action == BV_MENU_CLOSE) BV_MenuSetOpen(FALSE);
    if (action == BV_MENU_HELP)
    {
        // Escape from the sheet returns to the page that opened it.
        bv_menu_sheet = bv_menu_page + 1;
        BV_MenuSetOpen(FALSE);
        cvar_set("bv_help", "1");
    }
    if (action == BV_MENU_ENGINE)
    {
        BV_MenuSetOpen(FALSE);
        localcmd("menu_options\n");
    }
    if (action == BV_MENU_QUIT) { bv_menu_return = bv_menu_page; BV_MenuPage(5); }
    if (action == BV_MENU_ACCEPT)
    {
        if (bv_menu_page == 4) BV_MenuLaunch(bv_menu_request);
        else { BV_MenuSetOpen(FALSE); localcmd("quit\n"); }
    }
    if (action == BV_MENU_BACK) BV_MenuPage(bv_menu_return);
    if (action == BV_MENU_POINTS)
    {
        cvar_set("bv_match_points", ftos(value));
        localcmd(strcat("seta bv_match_points ", ftos(value), "\n"));
    }
    if (action == BV_MENU_SETTING) BV_MenuAdjust(value, direction);
    if (action == BV_MENU_CATEGORY)
    {
        bv_menu_settings_page = value;
        bv_menu_pressed = -1; bv_menu_drag = -1;
    }
    if (action == BV_MENU_HUD)
    {
        cvar_set("bv_hud_style", ftos(value));
        localcmd(strcat("seta bv_hud_style ", ftos(value), "\n"));
    }
};

void(float x, float y, float width, float height, string title, string detail,
    float setting, float divider) BV_MenuSetting =
{
    local float i, value, track, length, fraction, middle;
    local string label;
    i = BV_MenuWidget(x, y, width, height, BV_MENU_SETTING, setting);
    middle = y + height * 0.5;
    fraction = BV_Clamp(BV_MenuGlow(i) * 2, 0, 1);
    BV_RoundBox(x - 14, y + 2, width + 28, height - 4, 14, BV_MENU_WHITE, bv_menu_alpha * 0.16 * fraction);
    // A line only separates two rows, and steps aside for the focused one.
    if (divider) BV_MenuRule(x, y, width, 1 - BV_Clamp((bv_menu_glow[i] + bv_menu_glow[i - 1]) * 2.5, 0, 1));
    BV_MenuStrong(x, middle - 3, title, 15, BV_MENU_WHITE, 250);
    BV_MenuText(x, middle + 14, detail, 13, BV_MENU_SOFT, 250);
    value = BV_MenuSettingValue(setting);
    if (BV_MenuSettingToggle(setting))
    {
        bv_menu_knob[setting] = BV_MenuApproach(bv_menu_knob[setting], value != 0, 20);
        fraction = bv_menu_knob[setting];
        // A dark bed keeps the track even over the bright sand and ball.
        BV_RoundBox(x + width - 46, middle - 13, 46, 26, 13, '0.24 0.29 0.35', bv_menu_alpha * 0.92 * (1 - fraction));
        BV_RoundBox(x + width - 46, middle - 13, 46, 26, 13, BV_MENU_SUN, bv_menu_alpha * fraction);
        BV_Disc(x + width - 33 + 20 * fraction, middle, 22, BV_MENU_WHITE, bv_menu_alpha);
    }
    else
    {
        track = x + width * 0.56; length = width * 0.44 - 56;
        bv_menu_track_x[i] = track; bv_menu_track_w[i] = length;
        fraction = value;
        label = strcat(ftos(BV_Round(value * 100)), "%");
        if (setting == 4) { fraction = (value - 0.5) / 9.5; label = BV_Decimal(value); }
        if (setting == 5) { fraction = (value - 80) / 40; label = ftos(BV_Round(value)); }
        fraction = BV_Clamp(fraction, 0, 1);
        BV_RoundBox(track, middle - 2, length, 4, 2, '0.36 0.42 0.49', bv_menu_alpha);
        BV_RoundBox(track, middle - 2, length * fraction, 4, 2, BV_MENU_SUN, bv_menu_alpha);
        BV_Disc(track + length * fraction, middle, 18, BV_MENU_WHITE, bv_menu_alpha);
        BV_MenuText(x + width - BV_GlyphsWidth(label, 15, BV_FACE_TEXT), middle + 5.5, label, 15, BV_MENU_WHITE, 48);
    }
};

string(float impulse) BV_MenuSessionName =
{
    if (impulse == 31) return "passing";
    if (impulse == 32) return "setting";
    if (impulse == 33) return "attacking";
    if (impulse == 35) return "free play";
    return "serving";
};

string() BV_MenuScore =
{
    return strcat("Blue ", ftos(getstatf(BV_STAT_HOME_SCORE)), " ~ ",
        ftos(getstatf(BV_STAT_AWAY_SCORE)), " Red");
};

// Only these two actions exist in a confirmation. No tabs or footer can
// replace its destination or evade the decision it is asking about.
void() BV_MenuConfirmation =
{
    local string title, detail, action;
    title = "Start over?"; action = "New match";
    if (bv_menu_request != 34)
    {
        title = strcat("Start ", BV_MenuSessionName(bv_menu_request), "?");
        action = "Start practice";
    }
    detail = strcat("Your match ends here. ", BV_MenuScore(), ".");
    if (bv_menu_page == 5)
    {
        title = "Quit the game?"; action = "Quit";
        detail = "Your practice session ends here.";
        if (getstatf(BV_STAT_MATCH)) detail = strcat("Your match ends here. ", BV_MenuScore(), ".");
        if (!bv_menu_in_session && !getstatf(BV_STAT_MATCH)) detail = "The beach will be here.";
    }
    BV_MenuTitle(292, title, 44, detail);
    BV_MenuButton(bv_menu_left, 358, 150, 48, "Cancel", BV_MENU_BACK, 0, 0);
    BV_MenuButton(bv_menu_left + 162, 358, 170, 48, action, BV_MENU_ACCEPT, 0, -1);
};

void(float x, float y) BV_MenuPoints =
{
    local float i, points;
    BV_MenuText(x, y + 23.5, "First to", 15, BV_MENU_SOFT, 70);
    x = x + 72;
    BV_RoundBox(x, y, 192, 36, 18, BV_MENU_WHITE, bv_menu_alpha * 0.12);
    for (i = 0; i < 3; i = i + 1)
    {
        points = 7; if (i == 1) points = 11; if (i == 2) points = 21;
        BV_MenuSegment(x + 64 * i, y, 64, ftos(points), BV_MENU_POINTS, points, cvar("bv_match_points") == points);
    }
};

void() BV_MenuNewMatch =
{
    BV_MenuTitle(260, "New match", 44, "You and three bots. Win by two.");
    // Keep Cancel first in the reading order; the length choices follow.
    BV_MenuButton(bv_menu_left + 182, 390, 130, 48, "Cancel", BV_MENU_BACK, 0, 0);
    BV_MenuButton(bv_menu_left, 390, 170, 48, "Start match", BV_MENU_START_NEW, 0, 1);
    BV_MenuPoints(bv_menu_left, 326);
};

void(float resume, float finished) BV_MenuHome =
{
    local float action, value, live;
    local string title, detail, label;
    live = getstatf(BV_STAT_MATCH);
    title = "Your serve."; detail = "Beach doubles. You and three bots.";
    label = "Start match"; action = BV_MENU_PLAY; value = 34;
    if (resume)
    {
        title = "Welcome back."; label = "Resume"; action = BV_MENU_CLOSE;
        detail = strcat(BV_ModeLabel(getstatf(BV_STAT_MODE)), ", right where you left it.");
        if (live) detail = strcat(BV_MenuScore(), "  `  First to ", ftos(getstatf(BV_STAT_GOAL)));
    }
    if (finished)
    {
        title = "Good game.";
        if (getstatf(BV_STAT_HOME_SCORE) > getstatf(BV_STAT_AWAY_SCORE)) title = "You won.";
        detail = BV_MenuScore(); label = "Play again";
    }
    BV_MenuTitle(282, title, 64, detail);
    BV_MenuButton(bv_menu_left, 354, 184, 52, label, action, value, 1);
    if (resume) BV_MenuButton(bv_menu_left + 196, 354, 144, 52, "New match", BV_MENU_NEW_SETUP, 0, 0);
    else BV_MenuPoints(bv_menu_left, 434);
    if (!resume && !finished && autocvar_bv_matches_started < 3)
        BV_MenuLink(bv_menu_left, 488, "New here? Learn your first serve  ^", 15, BV_MENU_PAGE, 2);
};

void(float x, float y, string title, string detail, float value) BV_MenuTile =
{
    local float i, glow;
    i = BV_MenuWidget(x, y, 234, 88, BV_MENU_PLAY, value);
    glow = BV_MenuGlow(i);
    BV_MenuGlass(i, x, y, 234, 88, 16, 0.13, glow);
    BV_MenuStrong(x + 20, y + 41, title, 20, BV_MenuInk(BV_MENU_WHITE, glow), 194);
    BV_MenuText(x + 20, y + 62, detail, 13, BV_MenuInk(BV_MENU_SOFT, glow), 194);
};

void() BV_MenuPractice =
{
    BV_MenuTitle(204, "Practice", 44, "Pick one thing. Make it better.");
    BV_MenuTile(bv_menu_left, 268, "Serving", "Placement and power", 30);
    BV_MenuTile(bv_menu_left + 246, 268, "Passing", "Read and receive", 31);
    BV_MenuTile(bv_menu_left, 368, "Setting", "Put it where it belongs", 32);
    BV_MenuTile(bv_menu_left + 246, 368, "Attacking", "Timing, then choice", 33);
    BV_MenuLink(bv_menu_left, 476, "Free play. Just you and the court  ^", 15, BV_MENU_PLAY, 35);
};

void(float y, string number, string title, string detail) BV_MenuStep =
{
    BV_Glyphs(BV_MenuEdge(bv_menu_left, number, 34, BV_FACE_TITLE), y + 33, number, 34, BV_FACE_TITLE, BV_MENU_SUN, bv_menu_alpha, 40);
    BV_MenuStrong(bv_menu_left + 44, y + 17, title, 17, BV_MENU_WHITE, 430);
    BV_MenuText(bv_menu_left + 44, y + 39, detail, 15, BV_MENU_SOFT, 430);
};

void() BV_MenuLearn =
{
    BV_MenuTitle(204, "Your first serve", 44, "Three steps. Then make it yours.");
    BV_MenuStep(276, "1", "Aim across the net", "Move with WASD. Look with the mouse.");
    BV_MenuStep(340, "2", "Hold left click to toss", "Settle your feet while you wait.");
    BV_MenuStep(404, "3", "Release near the top", "Meet the ball with your hands.");
    BV_MenuButton(bv_menu_left, 484, 150, 48, "Try a serve", BV_MENU_PLAY, 30, 1);
    BV_MenuButton(bv_menu_left + 162, 484, 144, 48, "All controls", BV_MENU_HELP, 0, 0);
};

void(float x, float y) BV_MenuHudGallery =
{
    local float i, index, glow, selected, old_scale;
    local vector position, size;
    local string label, picture;
    picture = "gfx/bv_menu_court176.tga";
    if (bv_ui_scale * bv_ui_density > 1.3) picture = "gfx/bv_menu_court352.tga";
    for (i = 0; i < 3; i = i + 1)
    {
        index = BV_MenuWidget(x, y, 152, 100, BV_MENU_HUD, i);
        glow = BV_MenuGlow(index);
        selected = (autocvar_bv_hud_style == i);
        if (index == bv_menu_focus) BV_MenuSoft(x, y + 4, 152, 72, 18, '0 0.01 0.03', 0.5 * glow);
        if (selected) BV_RoundBox(x - 3, y - 3, 158, 78, 13, BV_MENU_SUN, bv_menu_alpha);
        if (index == bv_menu_focus)
            BV_RoundBox(x - 3, y - 3, 158, 78, 13, BV_MENU_WHITE, bv_menu_alpha * BV_Clamp(glow * 2.5, 0, 1) * (1 - selected * 0.4));
        position = '0 0 0'; position_x = x + bv_ui_shift_x; position_y = y + bv_ui_shift_y;
        size = '152 72 0';
        drawsubpic(position * bv_ui_scale, size * bv_ui_scale, picture,
            '0 0 0', '1 1 0', '1 1 1', bv_menu_alpha, 0);
        // The thumbnails use the same scoreboard renderer as live gameplay.
        old_scale = bv_ui_scale;
        bv_ui_scale = old_scale * 0.8;
        position = bv_ui_shift; bv_ui_shift = bv_ui_shift * (1 / 0.8);
        BV_HudMatchScore((x + 8) / 0.8, (y + 8) / 0.8, i, 7, 5, -1, bv_menu_alpha);
        bv_ui_shift = position;
        bv_ui_scale = old_scale;
        label = "Minimal"; if (i == 1) label = "Classic"; if (i == 2) label = "Competitive";
        position_x = BV_GlyphsWidth(label, 13, BV_FACE_BOLD);
        size = BV_MENU_SOFT; if (selected || index == bv_menu_focus) size = BV_MENU_WHITE;
        BV_MenuStrong(x + (152 - position_x) * 0.5, y + 93, label, 13, size, 150);
        x = x + 164;
    }
};

void(vector viewport) BV_MenuSettings =
{
    local float x, i;
    local string label;
    x = bv_menu_left;
    BV_MenuTitle(204, "Settings", 44, "");
    BV_RoundBox(x, 230, BV_MENU_COLUMN, 36, 18, BV_MENU_WHITE, bv_menu_alpha * 0.12);
    for (i = 0; i < 3; i = i + 1)
    {
        label = "Gameplay"; if (i == 1) label = "Sound and view"; if (i == 2) label = "Scoreboard";
        BV_MenuSegment(x + 160 * i, 230, 160, label, BV_MENU_CATEGORY, i, bv_menu_settings_page == i);
    }
    if (!bv_menu_settings_page)
    {
        BV_MenuSetting(x, 278, BV_MENU_COLUMN, 66, "Contact assist", "Hits for you while you hold a shot", 0, 0);
        BV_MenuSetting(x, 344, BV_MENU_COLUMN, 66, "Landing guide", "Shows where your shot will land", 1, 1);
        BV_MenuSetting(x, 410, BV_MENU_COLUMN, 66, "Contact motion", "A small camera pulse on contact", 2, 1);
    }
    else if (bv_menu_settings_page == 1)
    {
        BV_MenuSetting(x, 278, BV_MENU_COLUMN, 66, "Volume", "Everything you hear", 3, 0);
        BV_MenuSetting(x, 344, BV_MENU_COLUMN, 66, "Mouse speed", "How quickly you turn", 4, 1);
        BV_MenuSetting(x, 410, BV_MENU_COLUMN, 66, "Field of view", "How much court you see", 5, 1);
        BV_MenuLink(x, 492, "Advanced video and input  ^", 15, BV_MENU_ENGINE, 0);
    }
    else
    {
        BV_MenuHudGallery(x, 288);
        BV_MenuSetting(x, 398, BV_MENU_COLUMN, 54, "Court map", "Where everyone is", 6, 0);
        BV_MenuSetting(x, 452, BV_MENU_COLUMN, 54, "Coaching tips", "What to do next", 7, 1);
        BV_MenuSetting(x, 506, BV_MENU_COLUMN, 54, "Shot details", "Serve speed and hit stats", 8, 1);
        // Preview the chosen live score on the unobscured court as well.
        if (viewport_x > x + BV_MENU_COLUMN + 260)
            BV_HudMatchScore(viewport_x - 214, 48, autocvar_bv_hud_style, getstatf(BV_STAT_HOME_SCORE),
                getstatf(BV_STAT_AWAY_SCORE), getstatf(BV_STAT_SERVE_TEAM), bv_menu_alpha);
    }
};

string(float pixels) BV_MenuLogo =
{
    if (pixels <= 69) return "gfx/bv_logo66.tga";
    if (pixels <= 102) return "gfx/bv_logo97.tga";
    if (pixels <= 153) return "gfx/bv_logo146.tga";
    if (pixels <= 204) return "gfx/bv_logo194.tga";
    return "gfx/bv_logo292.tga";
};

void() BV_MenuStickFrame =
{
    local float key, direction;
    key = 0;
    // Hysteresis keeps a resting stick from taking focus. A held direction
    // repeats on the real clock, independently of frame rate or simulation.
    if (fabs(bv_menu_stick_x) > fabs(bv_menu_stick_y))
    {
        direction = bv_menu_stick_x;
        if (direction > 0.55) key = K_RIGHTARROW;
        if (direction < -0.55) key = K_LEFTARROW;
    }
    else
    {
        direction = bv_menu_stick_y;
        if (direction > 0.55) key = K_DOWNARROW;
        if (direction < -0.55) key = K_UPARROW;
    }
    if (!key)
    {
        if (fabs(direction) < 0.3) bv_menu_stick_key = 0;
        return;
    }
    if (bv_menu_stick_key != key)
    {
        bv_menu_stick_key = key;
        bv_menu_stick_repeat = gettime() + 0.4;
        BV_MenuMoveFocus(key);
    }
    else if (gettime() >= bv_menu_stick_repeat)
    {
        bv_menu_stick_repeat = gettime() + 0.14;
        BV_MenuMoveFocus(key);
    }
};

// The beach stays the picture; the shade falls away with it.
void(vector viewport, float reach, float alpha) BV_MenuShade =
{
    local vector size;
    BV_Box(0, 0, viewport_x, viewport_y, BV_MENU_SHADE, 0.18 * alpha);
    size = '0 0 0'; size_x = reach; size_y = viewport_y;
    // Sample inside the outer texels: the engine wraps pictures at their edges.
    drawsubpic('0 0 0', size * bv_ui_scale, "gfx/bv_menu_shade.tga",
        '0.004 0.02 0', '0.992 0.96 0', BV_MENU_SHADE, 0.88 * alpha, 0);
};

float(vector viewport) BV_MenuDraw =
{
    local float x, i, low, resume, finished, open, settle, now;
    local vector position, size;
    local string label;
    if (bv_menu_welcome && getstatf(BV_STAT_STATE) > 0)
    {
        bv_menu_welcome = FALSE;
        BV_MenuSetOpen(TRUE);
    }
    if (!bv_menu_open)
    {
        // Daylight returns over a moment instead of a single frame.
        x = 1 - (gettime() - bv_menu_closed) * 4.5;
        if (!bv_menu_closed || x <= 0 || x > 1 || cvar("bv_menutest")) return FALSE;
        viewport = BV_CanvasBegin(viewport);
        BV_MenuShade(viewport, bv_menu_reach, x * x);
        bv_ui_scale = 1;
        return FALSE;
    }
    // Independent of the engine's on-court HUD scale. Pointer coordinates use
    // the same transform, from small windows to 4K.
    viewport = BV_CanvasBegin(viewport);
    bv_menu_scale = bv_ui_scale;
    bv_menu_viewport = viewport;
    bv_menu_left = 64;
    if (viewport_x < 900) bv_menu_left = 44;
    now = gettime();
    bv_menu_step = BV_Clamp(now - bv_menu_last, 0, 0.1);
    open = 1; settle = 1;
    // Fixture captures run faster than real time and would catch the fade.
    if (!cvar("bv_menutest"))
    {
        open = 1 - BV_Clamp((now - bv_menu_started) * 5, 0, 1);
        open = 1 - open * open * open;
        settle = 1 - BV_Clamp((now - bv_menu_page_at) * 3.6, 0, 1);
        settle = 1 - settle * settle * settle;
    }
    if (!bv_menu_last)
        for (i = 0; i < 24; i = i + 1) bv_menu_glow[i] = 0;
    bv_menu_alpha = open;
    bv_menu_count = 0;

    // Pages with controls along the right of the column carry it further.
    i = 1080; if (bv_menu_page && bv_menu_page < 4) i = 1380;
    if (!bv_menu_reach) bv_menu_reach = i;
    bv_menu_reach = BV_MenuApproach(bv_menu_reach, i, 8);
    BV_MenuShade(viewport, bv_menu_reach, open);
    position = '0 0 0';
    position_x = bv_menu_left - 1; position_y = 46; size = '86.2 78.2 0';
    drawsubpic(position * bv_ui_scale, size * bv_ui_scale, BV_MenuLogo(86.2 * bv_ui_scale * bv_ui_density),
        '0 0 0', '1 1 0', '1 1 1', open, 0);

    if (bv_menu_page < 4) BV_MenuTabs(bv_menu_left + 104, 68);
    bv_menu_alpha = open * settle;
    bv_ui_shift_y = (1 - settle) * 14;
    resume = (bv_menu_in_session || getstatf(BV_STAT_MATCH));
    finished = FALSE;
    if (getstatf(BV_STAT_MATCH))
        if (getstatf(BV_STAT_PHASE) == BV_MATCH_OVER) finished = TRUE;
    if (finished) resume = FALSE;
    if (bv_menu_page == 0) BV_MenuHome(resume, finished);
    if (bv_menu_page == 1) BV_MenuPractice();
    if (bv_menu_page == 2) BV_MenuLearn();
    if (bv_menu_page == 3) BV_MenuSettings(viewport);
    if (bv_menu_page == 6) BV_MenuNewMatch();
    else if (bv_menu_page >= 4) BV_MenuConfirmation();
    bv_ui_shift = '0 0 0';
    bv_menu_alpha = open;

    if (bv_menu_page < 4)
    {
        // Resume already leads back to the court from the first page.
        // Windows taller than the canvas keep the footer at their foot.
        x = bv_menu_left; low = viewport_y - 640;
        label = "Look around"; if (resume) label = "Back to court";
        if (!resume || bv_menu_page) x = BV_MenuLink(x, BV_MENU_FOOTER + low, label, 15, BV_MENU_CLOSE, 0);
        x = BV_MenuLink(x, BV_MENU_FOOTER + low, "Controls", 15, BV_MENU_HELP, 0);
        BV_MenuLink(x, BV_MENU_FOOTER + low, "Quit", 15, BV_MENU_QUIT, 0);
        if (autocvar_bv_menu_visits < 5)
        {
            label = "Arrows to move   `   Enter to select   `   Esc to go back";
            if (bv_menu_gamepad) label = "Stick to move   `   A to select   `   B to go back";
            // The pointer needs no instructions, so they step aside for it.
            i = 1; if (bv_menu_pointer) i = 0;
            bv_menu_hint = BV_MenuApproach(bv_menu_hint, i, 6);
            bv_menu_alpha = open * bv_menu_hint;
            BV_MenuText(bv_menu_left, 616 + low, label, 13, BV_MENU_SOFT * 0.8, BV_MENU_COLUMN);
            bv_menu_alpha = open;
        }
        if (bv_menu_focus >= bv_menu_count) bv_menu_focus = 4;
    }
    BV_MenuStickFrame();
    if (bv_menu_page < 4)
        if (bv_menu_focus >= 4) bv_menu_page_focus[bv_menu_page] = bv_menu_focus;
    bv_menu_last = now;
    bv_ui_scale = 1;
    return TRUE;
};

// Arrows follow visible geometry; Tab retains a predictable reading order.
// Strongly prefer items whose perpendicular spans overlap (same row/column).
void(float key) BV_MenuMoveFocus =
{
    local float i, old, best, vertical, forward, across, score, nearest, center, other;
    if (!bv_menu_count) return;
    old = BV_Clamp(bv_menu_focus, 0, bv_menu_count - 1);
    best = old; nearest = 1000000;
    vertical = FALSE;
    if (key == K_UPARROW || key == K_DOWNARROW) vertical = TRUE;
    for (i = 0; i < bv_menu_count; i = i + 1)
    {
        if (i == old) continue;
        if (vertical)
        {
            forward = bv_menu_y[i] + bv_menu_h[i] * 0.5 - bv_menu_y[old] - bv_menu_h[old] * 0.5;
            center = bv_menu_x[old] + bv_menu_w[old] * 0.5;
            across = 0;
            if (center < bv_menu_x[i]) across = bv_menu_x[i] - center;
            if (center > bv_menu_x[i] + bv_menu_w[i]) across = center - bv_menu_x[i] - bv_menu_w[i];
            other = fabs(bv_menu_x[i] + bv_menu_w[i] * 0.5 - center);
        }
        else
        {
            forward = bv_menu_x[i] + bv_menu_w[i] * 0.5 - bv_menu_x[old] - bv_menu_w[old] * 0.5;
            center = bv_menu_y[old] + bv_menu_h[old] * 0.5;
            across = 0;
            if (center < bv_menu_y[i]) across = bv_menu_y[i] - center;
            if (center > bv_menu_y[i] + bv_menu_h[i]) across = center - bv_menu_y[i] - bv_menu_h[i];
            other = fabs(bv_menu_y[i] + bv_menu_h[i] * 0.5 - center);
        }
        if ((key == K_LEFTARROW) || (key == K_UPARROW)) forward = -forward;
        if (!vertical && across > 0) continue;
        if (forward <= 0.1) continue;
        score = forward + across * 8 + other * 0.01;
        if (score < nearest) { best = i; nearest = score; }
    }
    bv_menu_focus = best;
    if (!vertical && bv_menu_action[old] == BV_MENU_POINTS && bv_menu_action[best] == BV_MENU_POINTS)
        BV_MenuActivate(best, 1);
    if (!vertical && bv_menu_action[old] == BV_MENU_CATEGORY && bv_menu_action[best] == BV_MENU_CATEGORY)
        BV_MenuActivate(best, 1);
    if (!vertical && bv_menu_action[old] == BV_MENU_HUD && bv_menu_action[best] == BV_MENU_HUD)
        BV_MenuActivate(best, 1);
    if (!vertical && old < 4 && best < 4 && bv_menu_page < 4)
    {
        BV_MenuPage(bv_menu_value[best]);
        bv_menu_focus = best;
    }
    bv_menu_pointer = FALSE;
};

float(float event, float key, float character, float device) CSQC_InputEvent =
{
    local float hit, old;
    if (event == IE_KEYDOWN || event == IE_KEYUP)
    {
        if (key >= K_PAD_UP && key <= K_PAD_RIGHT)
        {
            bv_menu_gamepad = TRUE;
            if (key == K_PAD_UP) key = K_UPARROW;
            else if (key == K_PAD_DOWN) key = K_DOWNARROW;
            else if (key == K_PAD_LEFT) key = K_LEFTARROW;
            else key = K_RIGHTARROW;
        }
        if (key == K_PAD_A) { bv_menu_gamepad = TRUE; key = K_ENTER; }
        if (key == K_PAD_B) { bv_menu_gamepad = TRUE; key = K_ESCAPE; }
    }
    if (event == IE_MOUSEABS) bv_menu_gamepad = FALSE;
    if (event == IE_KEYUP && key == bv_menu_release && bv_menu_release)
    {
        bv_menu_release = 0;
        return TRUE;
    }
    if (event == IE_KEYDOWN && key == K_ESCAPE)
    {
        bv_menu_release = key;
        if (!bv_menu_open) BV_MenuSetOpen(TRUE);
        else if (bv_menu_page >= 4) BV_MenuPage(bv_menu_return);
        else if (bv_menu_page) BV_MenuPage(0);
        else BV_MenuSetOpen(FALSE);
        return TRUE;
    }
    if (event == IE_KEYDOWN && key == K_F1)
    {
        bv_menu_release = key;
        BV_MenuSetOpen(!bv_menu_open);
        return TRUE;
    }
    // The console is always reachable, including from a malformed page.
    if (key == K_F12 && (event == IE_KEYDOWN || event == IE_KEYUP)) return FALSE;
    if (!bv_menu_open) return FALSE;
    if (event == IE_JOYAXIS)
    {
        bv_menu_gamepad = TRUE;
        if (key == 0) bv_menu_stick_x = character;
        if (key == 1) bv_menu_stick_y = character;
        return TRUE;
    }
    if (event == IE_MOUSEABS)
    {
        key = key / bv_menu_scale;
        character = character / bv_menu_scale;
        // Cursor capture can warp its position. Establish that baseline before
        // treating subsequent movement as an intentional switch to the mouse.
        if (!bv_menu_mouse_valid)
        {
            bv_menu_mouse_valid = TRUE;
            bv_menu_mouse_x = key; bv_menu_mouse_y = character;
            return TRUE;
        }
        if (bv_menu_mouse_x != key || bv_menu_mouse_y != character) bv_menu_pointer = TRUE;
        bv_menu_mouse_x = key; bv_menu_mouse_y = character;
        hit = BV_MenuHit();
        if (bv_menu_drag >= 0)
        {
            bv_menu_focus = bv_menu_drag;
            BV_MenuSlide(bv_menu_drag);
        }
        else if (hit >= 0 && bv_menu_pointer) bv_menu_focus = hit;
        return TRUE;
    }
    if (event != IE_KEYDOWN && event != IE_KEYUP) return TRUE;
    if (key == K_SHIFT) bv_menu_shift = event == IE_KEYDOWN;
    if (event == IE_KEYUP)
    {
        if (key == K_MOUSE1)
        {
            old = bv_menu_pressed;
            bv_menu_pressed = -1;
            if (bv_menu_drag >= 0) { bv_menu_drag = -1; return TRUE; }
            hit = BV_MenuHit();
            if (hit == old)
            {
                if (old < 0) return TRUE;
                // Clicking a slider label focuses it; only its track changes
                // the value. Toggles still activate anywhere on their row.
                if (bv_menu_action[old] == BV_MENU_SETTING && bv_menu_track_w[old] > 0) return TRUE;
                BV_MenuActivate(hit, 1);
            }
        }
        return TRUE;
    }
    if (key == K_MOUSE1)
    {
        hit = BV_MenuHit(); bv_menu_pressed = hit;
        if (hit >= 0) bv_menu_focus = hit;
        // QuakeC evaluates both sides of &&; guard array indices first.
        if (hit < 0) return TRUE;
        if (bv_menu_action[hit] == BV_MENU_SETTING &&
            bv_menu_track_w[hit] > 0 && bv_menu_mouse_x >= bv_menu_track_x[hit] - 6)
        {
            bv_menu_drag = hit;
            BV_MenuSlide(hit);
        }
        return TRUE;
    }
    if (key == K_MOUSE2)
    {
        bv_menu_release = key;
        if (bv_menu_page >= 4) BV_MenuPage(bv_menu_return);
        else if (bv_menu_page) BV_MenuPage(0);
        else BV_MenuSetOpen(FALSE);
        return TRUE;
    }
    if (key == K_TAB)
    {
        if (bv_menu_count)
        {
            hit = 1;
            if (bv_menu_shift) hit = -1;
            bv_menu_focus = bv_menu_focus + hit;
            if (bv_menu_focus >= bv_menu_count) bv_menu_focus = 0;
            if (bv_menu_focus < 0) bv_menu_focus = bv_menu_count - 1;
        }
        bv_menu_pointer = FALSE;
        return TRUE;
    }
    if ((key == 113 || key == 101) && bv_menu_page < 4)
    {
        hit = 1; if (key == 113) hit = -1;
        BV_MenuPage((bv_menu_page + hit + 4) - floor((bv_menu_page + hit + 4) / 4) * 4);
        return TRUE;
    }
    if (key == K_LEFTARROW || key == K_RIGHTARROW || key == K_UPARROW || key == K_DOWNARROW)
    {
        hit = 1; if (key == K_LEFTARROW) hit = -1;
        if (bv_menu_count && bv_menu_action[bv_menu_focus] == BV_MENU_SETTING &&
            (key == K_LEFTARROW || key == K_RIGHTARROW))
        {
            if (BV_MenuSettingToggle(bv_menu_value[bv_menu_focus])) BV_MenuSettingSet(bv_menu_value[bv_menu_focus], hit > 0);
            else BV_MenuActivate(bv_menu_focus, hit);
        }
        else BV_MenuMoveFocus(key);
        bv_menu_pointer = FALSE;
        return TRUE;
    }
    if (key == K_ENTER || key == K_SPACE || key == K_KP_ENTER)
    {
        bv_menu_release = key;
        BV_MenuActivate(bv_menu_focus, 1);
        return TRUE;
    }
    return TRUE;
};

float(string command) CSQC_ConsoleCommand =
{
    tokenize(command);
    if (argv(0) != "beach_menu") return FALSE;
    BV_MenuSetOpen(!bv_menu_open);
    return TRUE;
};

void() CSQC_Shutdown =
{
    if (bv_menu_open)
    {
        setcursormode(FALSE);
        sendevent("BeachMenu", "f", FALSE);
    }
    bv_menu_open = FALSE;
};

void() BV_MenuInit =
{
    local float i;
    registercommand("beach_menu");
    precache_pic("gfx/bv_menu_shade.tga", 0);
    if (!bv_menu_visits_recorded)
    {
        bv_menu_visits_recorded = TRUE;
        localcmd(strcat("seta bv_menu_visits ", ftos(autocvar_bv_menu_visits + 1), "\n"));
    }
    bv_menu_pressed = -1; bv_menu_drag = -1;
    for (i = 0; i < 4; i = i + 1) bv_menu_page_focus[i] = -1;
    bv_menu_in_session = !autocvar_bv_menu_auto;
    // Fixture capture and review modes must retain an unobstructed court.
    if (autocvar_bv_menu_auto && !cvar("bv_selftest") && !cvar("bv_visualtest") &&
        !cvar("bv_playtest") && !cvar("bv_matchtest") && !cvar("bv_bottest") &&
        !cvar("bv_receivetest") && !cvar("bv_blocktest") &&
        !cvar("bv_netview") && !cvar("bv_handview") && !cvar("bv_modelview")) bv_menu_welcome = TRUE;
};
