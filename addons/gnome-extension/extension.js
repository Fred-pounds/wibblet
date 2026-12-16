// Wibblet Tracker
//  1. Exposes the focused window's geometry on D-Bus so Ricky can sit on it
//     (position/size/state and the app's class name; never window titles or content).
//  2. Keeps Wibblet desktop widgets stacked just above the desktop-icons layer
//     and below every app window, so they stay clickable but never cover apps.
//     The full-screen "Wibblet layer" (weather, critters, doodles) goes under the cards.
//  3. Plays a little pop when an app opens a new window (if fun sounds are on).
//  4. Top-bar Ricky: level, quests and the focus timer, with a quick menu.
//  5. On the lock screen, Ricky waves at you until you're back.
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Meta from 'gi://Meta';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

const IFACE = `
<node>
  <interface name="org.wibblet.Tracker">
    <method name="GetFocus">
      <arg type="s" direction="out" name="json"/>
    </method>
    <method name="Version">
      <arg type="u" direction="out" name="version"/>
    </method>
    <method name="Sink"/>
  </interface>
</node>`;

const WIDGET_CLASS = 'Wibblet-widget';
const LAYER_TITLE = 'Wibblet layer';
const HOME = GLib.get_home_dir();
const SETTINGS = `${HOME}/.wibblet/settings.json`;
const POP = `${HOME}/.wibblet/sounds/pop.wav`;
const PANEL = `${HOME}/.wibblet/panel.json`;
const FOCUS = `${HOME}/.wibblet/focus.json`;
const ART = `${HOME}/.wibblet/art`;
const BIN = `${HOME}/.local/bin`;

function readJson(path) {
    try {
        const [ok, bytes] = GLib.file_get_contents(path);
        return ok ? JSON.parse(new TextDecoder().decode(bytes)) : null;
    } catch (e) {
        return null;
    }
}

function run(argv) {
    try {
        Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
    } catch (e) {
        log(`wibblet: could not run ${argv[0]}: ${e.message}`);
    }
}

function clock(secs) {
    secs = Math.max(0, Math.round(secs));
    return `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`;
}

export default class WibbletTracker extends Extension {
    enable() {
        this._dbus = Gio.DBusExportedObject.wrapJSObject(IFACE, this);
        this._dbus.export(Gio.DBus.session, '/org/wibblet/Tracker');

        this._managed = new Map();
        this._since = GLib.get_monotonic_time();
        this._createdId = global.display.connect('window-created', (_d, w) => {
            // X11 windows get their class a moment after creation
            GLib.timeout_add(GLib.PRIORITY_DEFAULT, 400, () => {
                this._manage(w);
                this._maybePop(w);
                return GLib.SOURCE_REMOVE;
            });
        });
        this._scanId = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 3, () => {
            this._scan();
            return GLib.SOURCE_CONTINUE;
        });
        // whenever focus moves (alt-tab, clicking an app or a widget), put widgets back under the apps
        this._focusId = global.display.connect('notify::focus-window', () => this._sink());
        this._scan();

        this._addPanel();
        this._tick = 0;
        this._tickId = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 1, () => {
            this._update();
            return GLib.SOURCE_CONTINUE;
        });
        this._modeId = Main.sessionMode.connect('updated', () => this._onMode());
        this._update();
        this._onMode();
    }

    // ---------- top-bar Ricky ----------
    _gicon(name) {
        return Gio.icon_new_for_string(`${ART}/${name}`);
    }

    _addPanel() {
        this._button = new PanelMenu.Button(0.5, 'Wibblet', false);
        const box = new St.BoxLayout({style_class: 'panel-status-menu-box'});
        this._icon = new St.Icon({gicon: this._gicon('ricky-panel.png'), icon_size: 20,
            y_align: Clutter.ActorAlign.CENTER});
        this._label = new St.Label({text: 'Wibblet', y_align: Clutter.ActorAlign.CENTER,
            style: 'font-weight: 800; margin-left: 4px;'});
        box.add_child(this._icon);
        box.add_child(this._label);
        this._button.add_child(box);
        this._button.menu.connect('open-state-changed', (_m, open) => {
            if (open)
                this._buildMenu();
        });
        Main.panel.addToStatusArea('wibblet', this._button, 0, 'right');
    }

    _focusState() {
        const f = readJson(FOCUS);
        if (!f || !f.phase)
            return null;
        const left = f.paused ? (f.paused_left ?? f.left ?? 0) : f.until - Date.now() / 1000;
        if (!f.paused && left <= 0)
            return null;
        return {phase: f.phase, paused: !!f.paused, left};
    }

    _update() {
        if (!this._button)
            return;
        if (this._tick++ % 4 === 0 || !this._panel)
            this._panel = readJson(PANEL);
        const p = this._panel;
        const f = this._focusState();
        let text, icon = 'ricky-panel.png';
        if (f) {
            text = `${f.paused ? '⏸' : f.phase === 'focus' ? '🎯' : '☕'} ${clock(f.left)}`;
            if (f.phase === 'focus')
                icon = 'ricky-panel-focus.png';
        } else if (p) {
            const done = p.quests.filter(q => q.done).length;
            text = `Lv ${p.level} · ⭐ ${done}/${p.quests.length}`;
        } else {
            text = 'Wibblet';
        }
        if (this._label.text !== text)
            this._label.text = text;
        if (this._iconName !== icon) {
            this._iconName = icon;
            this._icon.gicon = this._gicon(icon);
        }
        if (this._wave && this._waveLabel && p) {
            const done = p.quests.filter(q => q.done).length;
            this._waveLabel.text = `Come back soon! 💙\n⭐ ${done}/${p.quests.length} quests · Lv ${p.level}`;
        }
    }

    _buildMenu() {
        const m = this._button.menu;
        m.removeAll();
        const p = readJson(PANEL);
        const info = (text) => {
            const it = new PopupMenu.PopupMenuItem(text, {reactive: false});
            m.addMenuItem(it);
            return it;
        };
        const act = (text, argv) => {
            const it = new PopupMenu.PopupMenuItem(text);
            it.connect('activate', () => run(argv));
            m.addMenuItem(it);
        };
        if (p) {
            const bars = Math.round(10 * p.into / Math.max(1, p.need));
            const head = info(`💙 ${p.name} · Level ${p.level} ${p.rank}`);
            head.label.style = 'font-weight: 800;';
            info(`${'▰'.repeat(bars)}${'▱'.repeat(10 - bars)}  ${p.into}/${p.need} XP  ·  🔥 ${p.streak} day streak`);
            info(p.story);
            m.addMenuItem(new PopupMenu.PopupSeparatorMenuItem('Today\'s quests'));
            for (const q of p.quests)
                info(`${q.done ? '✅' : q.icon}  ${q.name}  ${q.done ? '' : `(${q.count}/${q.goal})`}`);
        } else {
            info('Your wibblet is waking up... 💤');
        }
        m.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        const f = this._focusState();
        act(f ? '⏹  Stop the focus timer' : '🎯  Start a 25 min focus', [`${BIN}/fun`, 'focus']);
        const who = (p && p.name) || 'your wibblet';
        act(`💬  Chat with ${who}`, [`${BIN}/fun`, 'chat']);
        act(`📖  ${who === 'your wibblet' ? 'The' : who + '\'s'} story`, [`${BIN}/fun`, 'story']);
        act('🏆  Trophy room', [`${BIN}/fun-play`, 'trophies']);
        act('🏠  Start page', ['xdg-open', 'http://127.0.0.1:7777']);
    }

    // ---------- lock screen ----------
    _onMode() {
        const locked = Main.sessionMode.isLocked;
        this._button?.set_visible(!locked);
        if (locked)
            this._showWave();
        else
            this._hideWave();
    }

    _showWave() {
        const group = Main.screenShield?._lockDialogGroup;
        if (this._wave || !group)
            return;
        const mon = Main.layoutManager.primaryMonitor;
        const box = new St.BoxLayout({vertical: true, reactive: false});
        this._waveLabel = new St.Label({text: 'Come back soon! 💙',
            style: 'background-color: #ffffff; color: #2b2340; border: 3px solid #2b2340; border-radius: 16px;' +
                   'padding: 8px 14px; font-weight: 800; font-size: 15px; text-align: center;'});
        const icon = new St.Icon({gicon: this._gicon('ricky-wave.png'), icon_size: 170});
        box.add_child(this._waveLabel);
        box.add_child(icon);
        group.add_child(box);
        box.set_position(mon.x + mon.width - 290, mon.y + mon.height - 300);
        icon.set_pivot_point(0.5, 1.0);
        icon.rotation_angle_z = -6;
        icon.ease({rotation_angle_z: 6, duration: 700, mode: Clutter.AnimationMode.EASE_IN_OUT_QUAD,
            repeatCount: -1, autoReverse: true});
        this._wave = box;
        this._update();
    }

    _hideWave() {
        this._wave?.destroy();
        this._wave = this._waveLabel = null;
    }

    Version() {
        return 5;
    }

    _soundsOn() {
        try {
            const [ok, bytes] = GLib.file_get_contents(SETTINGS);
            if (!ok)
                return true;
            return JSON.parse(new TextDecoder().decode(bytes)).sounds !== false;
        } catch (e) {
            return true;
        }
    }

    _maybePop(w) {
        try {
            // not during the login rush, not for dialogs, the desktop or our own windows
            if (GLib.get_monotonic_time() - this._since < 20 * 1000000)
                return;
            if (!w || w.get_window_type() !== Meta.WindowType.NORMAL || w.get_transient_for() ||
                w.customJS_ding || this._isWidget(w) || !this._soundsOn())
                return;
            if (!GLib.file_test(POP, GLib.FileTest.EXISTS))
                return;
            global.display.get_sound_player().play_from_file(Gio.File.new_for_path(POP), 'Wibblet pop', null);
        } catch (e) {
            // sounds are a bonus; never break anything over them
        }
    }

    Sink() {
        this._scan();
        this._sink();
    }

    disable() {
        if (this._tickId)
            GLib.source_remove(this._tickId);
        this._tickId = null;
        if (this._modeId)
            Main.sessionMode.disconnect(this._modeId);
        this._modeId = null;
        this._hideWave();
        this._button?.destroy();
        this._button = this._icon = this._label = this._panel = null;
        if (this._focusId)
            global.display.disconnect(this._focusId);
        this._focusId = null;
        this._dbus?.unexport();
        this._dbus = null;
        if (this._createdId)
            global.display.disconnect(this._createdId);
        if (this._scanId)
            GLib.source_remove(this._scanId);
        this._createdId = this._scanId = null;
        for (const [w, ids] of this._managed)
            ids.forEach(id => w.disconnect(id));
        this._managed?.clear();
    }

    _isWidget(w) {
        try {
            return !!w && w.get_wm_class() === WIDGET_CLASS;
        } catch (e) {
            return false;
        }
    }

    _scan() {
        for (const actor of global.get_window_actors())
            this._manage(actor.meta_window);
    }

    _manage(w) {
        if (!this._isWidget(w) || this._managed.has(w))
            return;
        const ids = [
            w.connect_after('raised', () => this._sink()),
            w.connect('unmanaged', () => this._managed.delete(w)),
        ];
        this._managed.set(w, ids);
        this._sink();
    }

    // All in the normal layer, bottom to top: [desktop icons] < [wibblet widgets] < [apps].
    // (The desktop-icons window is a normal window that keeps lowering itself.)
    _sink() {
        if (this._sinking)
            return;
        this._sinking = true;
        try {
            if (!this._managed.size)
                return;
            // lowest ends up last: [layer] < [cards] < [stickers]
            const stickers = [], cards = [], layers = [];
            for (const w of this._managed.keys()) {
                const t = w.get_title();
                (t === LAYER_TITLE ? layers : t === 'Wibblet sticker' ? stickers : cards).push(w);
            }
            [...stickers, ...cards, ...layers].forEach(w => w.lower());
            for (const actor of global.get_window_actors()) {
                const w = actor.meta_window;
                if (w?.customJS_ding)
                    w.lower();
            }
        } finally {
            this._sinking = false;
        }
    }

    GetFocus() {
        const w = global.display.focus_window;
        if (this._isWidget(w))
            return '{"skip": true}'; // clicking a widget shouldn't move Ricky
        if (!w || w.get_window_type() !== Meta.WindowType.NORMAL || w.customJS_ding)
            return '{}';
        const r = w.get_frame_rect();
        return JSON.stringify({
            id: w.get_id(),
            x: r.x, y: r.y, w: r.width, h: r.height,
            fullscreen: w.is_fullscreen(),
            minimized: w.minimized,
            // the app's class (e.g. "code", "google-chrome") so Ricky knows the *kind* of app; never titles
            app: w.get_wm_class() || '',
        });
    }
}
