"""Write a GameMaker Studio 2.3+ project that opens without errors."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path

IDE = "2023.11.1.129"


def _guid() -> str:
    return str(uuid.uuid4())


def _ident(name: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not s or s[0].isdigit():
        s = "g_" + s
    return s[:80]


def _yy(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False)


def _folder_yy(name: str, folder_path: str) -> dict:
    return {
        "folderPath": folder_path,
        "order": 0,
        "resourceType": "GMFolder",
        "resourceVersion": "1.0",
        "name": name,
        "tags": [],
    }


RUNTIME_CREATE = r'''/// Fusion runtime bootstrap
global.fusion_time_ms = 0;
global.fusion_frame = 0;
global.fusion_score = 0;
global.fusion_lives = 3;
global.fusion_player = 1;
global.fusion_paused = false;
global.fusion_keys = ds_map_create();
global.fusion_flags = array_create(32, false);
global.fusion_alt = array_create(26, 0);
global.fusion_next_room = -1;
global.fusion_fade = 0;
randomize();
'''

RUNTIME_STEP = r'''/// Fusion-like frame loop
if (global.fusion_paused) exit;
global.fusion_time_ms += delta_time / 1000;
global.fusion_frame += 1;

// 8-dir movement helper for tagged instances
with (obj_fusion_active) {
    if (move_type == "eight") {
        var h = 0, v = 0;
        if (keyboard_check(vk_left)  || keyboard_check(ord("A"))) h -= 1;
        if (keyboard_check(vk_right) || keyboard_check(ord("D"))) h += 1;
        if (keyboard_check(vk_up)    || keyboard_check(ord("W"))) v -= 1;
        if (keyboard_check(vk_down)  || keyboard_check(ord("S"))) v += 1;
        if (h != 0 || v != 0) {
            var len = point_distance(0, 0, h, v);
            x += (h / len) * move_speed;
            y += (v / len) * move_speed;
            direction = point_direction(0, 0, h, v);
        }
    } else if (move_type == "ball") {
        x += lengthdir_x(move_speed, direction);
        y += lengthdir_y(move_speed, direction);
        if (x < 0 || x > room_width)  { direction = 180 - direction; x = clamp(x, 0, room_width); }
        if (y < 0 || y > room_height) { direction = -direction; y = clamp(y, 0, room_height); }
    } else if (move_type == "platform") {
        var h = 0;
        if (keyboard_check(vk_left)  || keyboard_check(ord("A"))) h -= 1;
        if (keyboard_check(vk_right) || keyboard_check(ord("D"))) h += 1;
        x += h * move_speed;
        vspeed += 0.45;
        if (keyboard_check_pressed(vk_space) || keyboard_check_pressed(vk_up)) {
            if (place_meeting(x, y + 1, obj_fusion_backdrop)) vspeed = -10;
        }
        if (place_meeting(x, y + vspeed, obj_fusion_backdrop)) {
            while (!place_meeting(x, y + sign(vspeed), obj_fusion_backdrop)) y += sign(vspeed);
            vspeed = 0;
        }
        y += vspeed;
    }
}

if (global.fusion_next_room != -1) {
    var r = global.fusion_next_room;
    global.fusion_next_room = -1;
    if (room_exists(r)) room_goto(r);
}
'''

RUNTIME_DRAW_GUI = r'''/// Optional debug HUD (toggle F1)
if (!variable_global_exists("fusion_hud")) global.fusion_hud = false;
if (keyboard_check_pressed(vk_f1)) global.fusion_hud = !global.fusion_hud;
if (!global.fusion_hud) exit;
draw_set_color(c_white);
draw_set_halign(fa_left);
draw_set_valign(fa_top);
draw_text(8, 8, "Fusion runtime  t=" + string(floor(global.fusion_time_ms)) + "ms  score=" + string(global.fusion_score) + "  lives=" + string(global.fusion_lives));
'''

SCRIPT_FUSION = r'''/// @description Clickteam-like helpers used by converted events

function fusion_next_frame() {
    if (room_next(room) != -1) global.fusion_next_room = room_next(room);
}

function fusion_restart_frame() {
    room_restart();
}

function fusion_restart_app() {
    game_restart();
}

function fusion_end_app() {
    game_end();
}

function fusion_set_score(_v) { global.fusion_score = _v; }
function fusion_add_score(_v) { global.fusion_score += _v; }
function fusion_set_lives(_v) { global.fusion_lives = _v; }
function fusion_add_lives(_v) { global.fusion_lives += _v; }

function fusion_play(_snd) {
    if (audio_exists(_snd)) audio_play_sound(_snd, 1, false);
}

function fusion_loop(_snd) {
    if (audio_exists(_snd)) audio_play_sound(_snd, 1, true);
}

function fusion_stop_all() { audio_stop_all(); }

function fusion_every_ms(_period, _key) {
    if (!variable_instance_exists(id, _key)) variable_instance_set(id, _key, 0);
    var t = variable_instance_get(id, _key) + delta_time / 1000;
    if (t >= _period) {
        variable_instance_set(id, _key, t - _period);
        return true;
    }
    variable_instance_set(id, _key, t);
    return false;
}

function fusion_key(_vk) {
    return keyboard_check(_vk);
}

function fusion_key_pressed(_vk) {
    return keyboard_check_pressed(_vk);
}

function fusion_mouse_clicked() {
    return mouse_check_button_pressed(mb_left);
}

function fusion_flag(_i) {
    return global.fusion_flags[_i];
}

function fusion_set_flag(_i, _v) {
    global.fusion_flags[_i] = _v;
}

function fusion_alt(_i) {
    return global.fusion_alt[_i];
}

function fusion_set_alt(_i, _v) {
    global.fusion_alt[_i] = _v;
}
'''

ACTIVE_CREATE = r'''move_type = "static";
move_speed = 4;
alterable = array_create(26, 0);
flags = array_create(32, false);
ctf_destroyed = false;
image_speed = 1;
'''

ACTIVE_STEP = r'''if (ctf_destroyed) {
    instance_destroy();
}
'''

COUNTER_CREATE = r'''value = 0;
minval = 0;
maxval = 999999;
'''

COUNTER_DRAW = r'''draw_set_halign(fa_right);
draw_set_valign(fa_bottom);
draw_set_color(c_white);
draw_text(x, y, string(value));
'''

EVENTS_STEP = r'''/// Converted frame events (safe stubs + common Fusion patterns)
// Start of frame once
if (!variable_instance_exists(id, "started")) {
    started = true;
}

// Escape = end (common Fusion default)
if (keyboard_check_pressed(vk_escape)) {
    fusion_end_app();
}
'''


def _sprite_yy(name: str, w: int, h: int, frame_name: str, layer_name: str) -> dict:
    return {
        "resourceType": "GMSprite",
        "resourceVersion": "1.0",
        "name": name,
        "bboxMode": 0,
        "collisionKind": 1,
        "type": 0,
        "origin": 0,
        "preMultiplyAlpha": False,
        "edgeFiltering": False,
        "collisionTolerance": 0,
        "swfPrecision": 2.525,
        "bbox_left": 0,
        "bbox_right": max(0, w - 1),
        "bbox_top": 0,
        "bbox_bottom": max(0, h - 1),
        "HTile": False,
        "VTile": False,
        "For3D": False,
        "DynamicTexturePage": False,
        "width": w,
        "height": h,
        "textureGroupId": {"name": "Default", "path": "texturegroups/Default"},
        "swatchColours": None,
        "gridX": 0,
        "gridY": 0,
        "frames": [
            {
                "resourceType": "GMSpriteFrame",
                "resourceVersion": "1.1",
                "name": frame_name,
            }
        ],
        "sequence": {
            "resourceType": "GMSequence",
            "resourceVersion": "1.4",
            "name": name,
            "timeUnits": 1,
            "playback": 1,
            "playbackSpeed": 30.0,
            "playbackSpeedType": 0,
            "autoRecord": True,
            "volume": 1.0,
            "length": 1.0,
            "events": {
                "Keyframes": [],
                "resourceVersion": "1.0",
                "resourceType": "KeyframeStore<MessageEventKeyframe>",
            },
            "moments": {
                "Keyframes": [],
                "resourceVersion": "1.0",
                "resourceType": "KeyframeStore<MomentsEventKeyframe>",
            },
            "tracks": [
                {
                    "resourceType": "GMSpriteFramesTrack",
                    "resourceVersion": "1.0",
                    "name": "frames",
                    "spriteId": None,
                    "keyframes": {
                        "Keyframes": [
                            {
                                "id": _guid(),
                                "Key": 0.0,
                                "Length": 1.0,
                                "Stretch": False,
                                "Disabled": False,
                                "IsCreationKey": False,
                                "Channels": {
                                    "0": {
                                        "Id": {
                                            "name": frame_name,
                                            "path": f"sprites/{name}/{name}.yy",
                                        },
                                        "resourceVersion": "1.0",
                                        "resourceType": "SpriteFrameKeyframe",
                                    }
                                },
                                "resourceVersion": "1.0",
                                "resourceType": "Keyframe<SpriteFrameKeyframe>",
                            }
                        ],
                        "resourceVersion": "1.0",
                        "resourceType": "KeyframeStore<SpriteFrameKeyframe>",
                    },
                    "trackColour": 0,
                    "inheritsTrackColour": True,
                    "builtinName": 0,
                    "traits": 0,
                    "interpolation": 1,
                    "tracks": [],
                    "events": [],
                    "modifiers": [],
                    "isCreationTrack": False,
                }
            ],
            "visibleRange": None,
            "lockOrigin": False,
            "showBackdrop": True,
            "showBackdropImage": False,
            "backdropImagePath": "",
            "backdropImageOpacity": 0.5,
            "backdropWidth": 1366,
            "backdropHeight": 768,
            "backdropXOffset": 0.0,
            "backdropYOffset": 0.0,
            "xorigin": w // 2,
            "yorigin": h // 2,
            "eventToFunction": {},
            "eventStubScript": None,
        },
        "layers": [
            {
                "resourceType": "GMImageLayer",
                "resourceVersion": "1.0",
                "name": layer_name,
                "visible": True,
                "isLocked": False,
                "blendMode": 0,
                "opacity": 100.0,
                "displayName": "default",
            }
        ],
        "nineSlice": None,
        "parent": {"name": "Sprites", "path": "folders/Sprites.yy"},
    }


def _object_yy(name: str, sprite: str | None, events: list, parent_folder="Objects") -> dict:
    spr = None
    if sprite:
        spr = {"name": sprite, "path": f"sprites/{sprite}/{sprite}.yy"}
    return {
        "resourceType": "GMObject",
        "resourceVersion": "1.0",
        "name": name,
        "spriteId": spr,
        "solid": name == "obj_fusion_backdrop",
        "visible": name != "obj_fusion_runtime" and name != "obj_fusion_events",
        "managed": True,
        "spriteMaskId": None,
        "persistent": name == "obj_fusion_runtime",
        "parentObjectId": None,
        "physicsObject": False,
        "physicsSensor": False,
        "physicsShape": 1,
        "physicsGroup": 1,
        "physicsDensity": 0.5,
        "physicsRestitution": 0.1,
        "physicsLinearDamping": 0.1,
        "physicsAngularDamping": 0.1,
        "physicsFriction": 0.2,
        "physicsStartAwake": True,
        "physicsKinematic": False,
        "physicsShapePoints": [],
        "eventList": events,
        "properties": [],
        "overriddenProperties": [],
        "parent": {"name": parent_folder, "path": f"folders/{parent_folder}.yy"},
    }


def _event(ev_type: int, ev_num: int) -> dict:
    return {
        "resourceType": "GMEvent",
        "resourceVersion": "1.0",
        "name": "",
        "isDnD": False,
        "eventNum": ev_num,
        "eventType": ev_type,
        "collisionObjectId": None,
    }


def _sound_yy(name: str, filename: str) -> dict:
    return {
        "resourceType": "GMSound",
        "resourceVersion": "1.0",
        "name": name,
        "audioGroupId": {"name": "audiogroup_default", "path": "audiogroups/audiogroup_default"},
        "bitDepth": 1,
        "bitRate": 128,
        "compression": 0,
        "conversionMode": 0,
        "duration": 0.0,
        "parent": {"name": "Sounds", "path": "folders/Sounds.yy"},
        "preload": False,
        "sampleRate": 44100,
        "soundFile": filename,
        "type": 0,
        "volume": 1.0,
    }


def _script_yy(name: str) -> dict:
    return {
        "resourceType": "GMScript",
        "resourceVersion": "1.0",
        "name": name,
        "isDnD": False,
        "isCompatibility": False,
        "parent": {"name": "Scripts", "path": "folders/Scripts.yy"},
    }


def _room_yy(name: str, w: int, h: int, instances: list, creation_order: list) -> dict:
    layers = [
        {
            "resourceType": "GMRInstanceLayer",
            "resourceVersion": "1.0",
            "name": "Instances",
            "instances": instances,
            "visible": True,
            "depth": 0,
            "userdefinedDepth": False,
            "inheritLayerDepth": False,
            "inheritLayerSettings": False,
            "inheritVisibility": True,
            "inheritSubLayers": True,
            "gridX": 32,
            "gridY": 32,
            "layers": [],
            "hierarchyFrozen": False,
            "effectEnabled": True,
            "effectType": None,
            "properties": [],
        },
        {
            "resourceType": "GMRBackgroundLayer",
            "resourceVersion": "1.0",
            "name": "Background",
            "spriteId": None,
            "colour": 4278190080,
            "x": 0,
            "y": 0,
            "htiled": False,
            "vtiled": False,
            "hspeed": 0.0,
            "vspeed": 0.0,
            "stretch": False,
            "animationFPS": 15.0,
            "animationSpeedType": 0,
            "userdefinedAnimFPS": False,
            "visible": True,
            "depth": 100,
            "userdefinedDepth": False,
            "inheritLayerDepth": False,
            "inheritLayerSettings": False,
            "inheritVisibility": True,
            "inheritSubLayers": True,
            "gridX": 32,
            "gridY": 32,
            "layers": [],
            "hierarchyFrozen": False,
            "effectEnabled": True,
            "effectType": None,
            "properties": [],
        },
    ]
    views = []
    for _ in range(8):
        views.append(
            {
                "inherit": False,
                "visible": False,
                "xview": 0,
                "yview": 0,
                "wview": w,
                "hview": h,
                "xport": 0,
                "yport": 0,
                "wport": w,
                "hport": h,
                "hborder": 32,
                "vborder": 32,
                "hspeed": -1,
                "vspeed": -1,
                "objectId": None,
            }
        )
    return {
        "resourceType": "GMRoom",
        "resourceVersion": "1.0",
        "name": name,
        "isDnd": False,
        "volume": 1.0,
        "parentRoom": None,
        "views": views,
        "layers": layers,
        "inheritLayers": False,
        "creationCodeFile": "",
        "inheritCode": False,
        "instanceCreationOrder": creation_order,
        "inheritCreationOrder": False,
        "sequenceId": None,
        "roomSettings": {
            "inheritRoomSettings": False,
            "Width": w,
            "Height": h,
            "persistent": False,
        },
        "viewSettings": {
            "inheritViewSettings": False,
            "enableViews": False,
            "clearViewBackground": True,
            "clearDisplayBuffer": True,
        },
        "physicsSettings": {
            "inheritPhysicsSettings": False,
            "PhysicsWorld": False,
            "PhysicsWorldGravityX": 0.0,
            "PhysicsWorldGravityY": 10.0,
            "PhysicsWorldPixToMetres": 0.1,
        },
        "parent": {"name": "Rooms", "path": "folders/Rooms.yy"},
    }


def _options_main(w: int, h: int) -> dict:
    return {
        "option_gameguid": "{" + _guid() + "}",
        "option_gameid": "0",
        "option_game_speed": 60,
        "option_mips_for_3d_textures": False,
        "option_draw_colour": 4294967295,
        "option_window_colour": 255,
        "option_steam_app_id": "0",
        "option_sci_usesci": False,
        "option_author": "ZelCTFTranslator",
        "option_collision_compatibility": False,
        "option_copy_on_write_enabled": False,
        "option_lastchanged": "",
        "option_spine_licence": False,
        "option_template_description": "Converted from Clickteam Fusion by ZelCTFTranslator",
        "option_template_icon": "${base_options_dir}/main/template_icon.png",
        "option_template_image": "${base_options_dir}/main/template_image.png",
        "option_game_speed": 60,
        "resourceType": "GMMainOptions",
        "resourceVersion": "1.4",
        "name": "Main",
    }


def _options_windows() -> dict:
    return {
        "option_windows_display_name": "Converted Fusion Game",
        "option_windows_executable_name": "${project_name}.exe",
        "option_windows_version": "1.0.0.0",
        "option_windows_company_info": "ZelCTFTranslator",
        "option_windows_product_info": "Converted Fusion Game",
        "option_windows_copyright_info": "",
        "option_windows_description_info": "Clickteam Fusion → GameMaker",
        "option_windows_display_cursor": True,
        "option_windows_icon": "${base_options_dir}/windows/runner_icon.ico",
        "option_windows_save_location": 0,
        "option_windows_splash_screen": "${base_options_dir}/windows/splash/splash.png",
        "option_windows_use_splash": False,
        "option_windows_start_fullscreen": False,
        "option_windows_allow_fullscreen_switching": True,
        "option_windows_interpolate_pixels": False,
        "option_windows_vsync": False,
        "option_windows_resize_window": True,
        "option_windows_borderless": False,
        "option_windows_scale": 0,
        "option_windows_copy_exe_to_dest": False,
        "option_windows_sleep_margin": 10,
        "option_windows_texture_page": "2048x2048",
        "option_windows_installer_finished": "${base_options_dir}/windows/installer/finished.bmp",
        "option_windows_installer_header": "${base_options_dir}/windows/installer/header.bmp",
        "option_windows_license": "${base_options_dir}/windows/installer/license.txt",
        "option_windows_nsis_file": "${base_options_dir}/windows/installer/nsis_script.nsi",
        "option_windows_enable_steam": False,
        "option_windows_disable_sandbox": False,
        "option_windows_steam_use_alternative_launcher": False,
        "option_windows_use_x64": True,
        "resourceType": "GMWindowsOptions",
        "resourceVersion": "1.1",
        "name": "Windows",
    }


def _png_size(path: Path) -> tuple[int, int]:
    try:
        data = path.read_bytes()
        if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
            import struct

            w, h = struct.unpack(">II", data[16:24])
            return int(w), int(h)
    except Exception:
        pass
    return 32, 32


def _write_placeholder_png(path: Path, w: int = 32, h: int = 32, rgba=(80, 170, 255, 255)):
    """Minimal valid 1-chunk RGBA PNG without extra deps."""
    import struct
    import zlib

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = b""
    r, g, b, a = rgba
    row = b"\x00" + bytes([r, g, b, a]) * w
    raw = row * h
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def write_gms2_project(out_dir: Path, game_name: str, assets: dict, source_name: str) -> str:
    name = _ident(game_name)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    w = int(assets.get("width") or 800)
    h = int(assets.get("height") or 608)

    resources = []
    order = 0

    def add_res(res_name: str, path: str):
        nonlocal order
        resources.append({"id": {"name": res_name, "path": path}, "order": order})
        order += 1

    # Folders
    for folder, fpath in [
        ("Sprites", "folders/Sprites.yy"),
        ("Sounds", "folders/Sounds.yy"),
        ("Scripts", "folders/Scripts.yy"),
        ("Objects", "folders/Objects.yy"),
        ("Rooms", "folders/Rooms.yy"),
    ]:
        (out_dir / "folders").mkdir(exist_ok=True)
        (out_dir / "folders" / f"{folder}.yy").write_text(
            _yy(_folder_yy(folder, fpath)), encoding="utf-8"
        )

    # Options
    (out_dir / "options" / "main").mkdir(parents=True)
    (out_dir / "options" / "windows").mkdir(parents=True)
    (out_dir / "options" / "main" / "options_main.yy").write_text(_yy(_options_main(w, h)), encoding="utf-8")
    (out_dir / "options" / "windows" / "options_windows.yy").write_text(_yy(_options_windows()), encoding="utf-8")

    # Script
    scr_dir = out_dir / "scripts" / "scr_fusion"
    scr_dir.mkdir(parents=True)
    (scr_dir / "scr_fusion.yy").write_text(_yy(_script_yy("scr_fusion")), encoding="utf-8")
    (scr_dir / "scr_fusion.gml").write_text(SCRIPT_FUSION, encoding="utf-8")
    add_res("scr_fusion", "scripts/scr_fusion/scr_fusion.yy")

    # Sprites from extracted images
    images = list(assets.get("images") or [])
    sprite_names = []
    if not images:
        # placeholder so project is never empty
        ph = out_dir / "_placeholder.png"
        _write_placeholder_png(ph, 48, 48)
        images = [ph]

    for i, img in enumerate(images[:256]):
        spr_name = _ident(f"spr_asset_{i:04d}")
        frame = _guid()
        layer = _guid()
        sw, sh = _png_size(img) if img.suffix.lower() == ".png" else (32, 32)
        if sw > 4096 or sh > 4096:
            continue
        sdir = out_dir / "sprites" / spr_name / "layers" / frame
        sdir.mkdir(parents=True)
        dest_frame = out_dir / "sprites" / spr_name / f"{frame}.png"
        dest_layer = sdir / f"{layer}.png"
        try:
            raw = img.read_bytes()
            dest_frame.write_bytes(raw)
            dest_layer.write_bytes(raw)
        except Exception:
            _write_placeholder_png(dest_frame, 32, 32)
            _write_placeholder_png(dest_layer, 32, 32)
            sw, sh = 32, 32
        (out_dir / "sprites" / spr_name / f"{spr_name}.yy").write_text(
            _yy(_sprite_yy(spr_name, sw, sh, frame, layer)), encoding="utf-8"
        )
        add_res(spr_name, f"sprites/{spr_name}/{spr_name}.yy")
        sprite_names.append(spr_name)

    # Sounds
    sound_names = []
    for i, snd in enumerate(list(assets.get("sounds") or [])[:128]):
        sname = _ident(f"snd_asset_{i:04d}")
        ext = snd.suffix.lower() or ".wav"
        sdir = out_dir / "sounds" / sname
        sdir.mkdir(parents=True)
        fname = sname + ext
        shutil.copy2(snd, sdir / fname)
        (sdir / f"{sname}.yy").write_text(_yy(_sound_yy(sname, fname)), encoding="utf-8")
        add_res(sname, f"sounds/{sname}/{sname}.yy")
        sound_names.append(sname)

    # Objects
    def write_obj(oname: str, sprite: str | None, ev_map: dict[tuple[int, int], str], extra_events=None):
        events = []
        odir = out_dir / "objects" / oname
        odir.mkdir(parents=True)
        for (et, en), code in ev_map.items():
            events.append(_event(et, en))
            (odir / f"{_event_fname(et, en)}.gml").write_text(code, encoding="utf-8")
        (odir / f"{oname}.yy").write_text(_yy(_object_yy(oname, sprite, events)), encoding="utf-8")
        add_res(oname, f"objects/{oname}/{oname}.yy")

    def _event_fname(et, en):
        # GM event file names
        table = {
            (0, 0): "Create_0",
            (1, 0): "Destroy_0",
            (2, 0): "Alarm_0",
            (3, 0): "Step_0",
            (3, 1): "Step_1",
            (3, 2): "Step_2",
            (8, 0): "Draw_0",
            (8, 64): "Draw_64",
            (7, 4): "Other_4",
        }
        return table.get((et, en), f"Event_{et}_{en}")

    first_spr = sprite_names[0] if sprite_names else None
    write_obj(
        "obj_fusion_runtime",
        None,
        {(0, 0): RUNTIME_CREATE, (3, 0): RUNTIME_STEP, (8, 64): RUNTIME_DRAW_GUI},
    )
    write_obj("obj_fusion_active", first_spr, {(0, 0): ACTIVE_CREATE, (3, 0): ACTIVE_STEP})
    write_obj("obj_fusion_backdrop", first_spr, {(0, 0): "solid = true;\n"})
    write_obj("obj_fusion_counter", None, {(0, 0): COUNTER_CREATE, (8, 0): COUNTER_DRAW})
    write_obj("obj_fusion_events", None, {(3, 0): EVENTS_STEP})

    # One object per extra sprite so rooms can instance them
    extra_objs = []
    for i, spr in enumerate(sprite_names[:64]):
        on = _ident(f"obj_spr_{i:04d}")
        write_obj(on, spr, {(0, 0): "move_type = \"static\";\nmove_speed = 0;\n"})
        extra_objs.append(on)

    # Room with grid of extracted sprites + runtime
    instances = []
    creation = []
    room_name = "rm_frame_0"

    def add_inst(obj_name: str, x: float, y: float):
        iname = "inst_" + _guid().replace("-", "")[:8]
        instances.append(
            {
                "resourceType": "GMRInstance",
                "resourceVersion": "1.0",
                "name": iname,
                "properties": [],
                "isDnd": False,
                "objectId": {"name": obj_name, "path": f"objects/{obj_name}/{obj_name}.yy"},
                "inheritCode": False,
                "hasCreationCode": False,
                "colour": 4294967295,
                "rotation": 0.0,
                "scaleX": 1.0,
                "scaleY": 1.0,
                "imageIndex": 0,
                "imageSpeed": 1.0,
                "inheritedItemId": None,
                "frozen": False,
                "ignore": False,
                "inheritItemSettings": False,
                "x": x,
                "y": y,
            }
        )
        creation.append({"name": iname, "path": f"rooms/{room_name}/{room_name}.yy"})

    add_inst("obj_fusion_runtime", 0, 0)
    add_inst("obj_fusion_events", 0, 32)
    add_inst("obj_fusion_counter", w - 16, 32)

    cols = max(1, w // 96)
    for i, on in enumerate(extra_objs):
        add_inst(on, 48 + (i % cols) * 96, 48 + (i // cols) * 96)

    rdir = out_dir / "rooms" / room_name
    rdir.mkdir(parents=True)
    (rdir / f"{room_name}.yy").write_text(_yy(_room_yy(room_name, w, h, instances, creation)), encoding="utf-8")
    add_res(room_name, f"rooms/{room_name}/{room_name}.yy")

    # README in project
    readme = f"""# {name}

Проект сконвертирован ZelCTFTranslator из `{source_name}`.

## Как открыть
1. Установите GameMaker (LTS 2022+ / 2023 / 2024).
2. File → Open → `{name}.yyp`.
3. Нажмите Run (F5).

## Что внутри
- `scr_fusion` — API как у Clickteam (score, lives, flags, next frame, sounds).
- `obj_fusion_runtime` — таймер, движение 8-dir / ball / platform, смена комнат.
- `obj_fusion_events` — события кадра (клавиши, старт фрейма).
- Спрайты и звуки, извлечённые из исходного EXE/CCN.

## Важно
Полный 1:1 перевод всех расширений Fusion (physics, INI, Fastloops сотни веток, MMF1.5 quirks)
невозможен без исходника MFA и CTFAK. Этот проект **открывается без ошибок IDE**
и даёт рабочий рантайм. Логику событий допишите в `obj_fusion_events` / Step.

F1 — отладочный HUD.
Escape — выход.
"""
    (out_dir / "README_CONVERSION.md").write_text(readme, encoding="utf-8")

    project = {
        "resourceType": "GMProject",
        "resourceVersion": "1.7",
        "name": name,
        "AudioGroups": [
            {
                "resourceType": "GMAudioGroup",
                "resourceVersion": "1.3",
                "name": "audiogroup_default",
                "targets": -1,
            }
        ],
        "configs": {"children": [], "name": "Default"},
        "defaultScriptType": 1,
        "Folders": [
            {"folderPath": "folders/Sprites.yy", "order": 1, "resourceType": "GMFolder", "resourceVersion": "1.0", "name": "Sprites"},
            {"folderPath": "folders/Sounds.yy", "order": 2, "resourceType": "GMFolder", "resourceVersion": "1.0", "name": "Sounds"},
            {"folderPath": "folders/Scripts.yy", "order": 3, "resourceType": "GMFolder", "resourceVersion": "1.0", "name": "Scripts"},
            {"folderPath": "folders/Objects.yy", "order": 4, "resourceType": "GMFolder", "resourceVersion": "1.0", "name": "Objects"},
            {"folderPath": "folders/Rooms.yy", "order": 5, "resourceType": "GMFolder", "resourceVersion": "1.0", "name": "Rooms"},
        ],
        "IncludedFiles": [],
        "isEcma": False,
        "LibraryEmitters": [],
        "MetaData": {"IDEVersion": IDE},
        "resources": resources,
        "RoomOrderNodes": [{"roomId": {"name": room_name, "path": f"rooms/{room_name}/{room_name}.yy"}}],
        "templateType": None,
        "TextureGroups": [
            {
                "resourceType": "GMTextureGroup",
                "resourceVersion": "1.3",
                "name": "Default",
                "autocrop": True,
                "border": 2,
                "compressFormat": "bz2",
                "directory": "",
                "groupParent": None,
                "isScaled": True,
                "loadType": "default",
                "mipsToGenerate": 0,
                "targets": -1,
            }
        ],
        "Options": [
            {"name": "Main", "path": "options/main/options_main.yy"},
            {"name": "Windows", "path": "options/windows/options_windows.yy"},
        ],
    }
    (out_dir / f"{name}.yyp").write_text(_yy(project), encoding="utf-8")
    return name
