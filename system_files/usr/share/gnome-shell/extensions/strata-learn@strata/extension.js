import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class StrataLearnExtension extends Extension {
    enable() {
        this._running = new Set();
        this._focus = global.display.connect('notify::focus-window', () => this._recordFocus());
        const system = Shell.AppSystem.get_default();
        this._state = system.connect('app-state-changed', (_system, app) => this._onAppState(app));
        this._recordFocus();
    }

    disable() {
        if (this._focus) {
            global.display.disconnect(this._focus);
            this._focus = 0;
        }
        if (this._state) {
            Shell.AppSystem.get_default().disconnect(this._state);
            this._state = 0;
        }
        this._running = new Set();
    }

    _learnDir() {
        return GLib.build_filenamev([GLib.get_home_dir(), '.local', 'share', 'strata-learn']);
    }

    _paused() {
        const paused = Gio.File.new_for_path(GLib.build_filenamev([this._learnDir(), 'PAUSED']));
        return paused.query_exists(null);
    }

    _appId(win) {
        if (!win)
            return '';
        const tracker = Shell.WindowTracker.get_default();
        const app = tracker.get_window_app(win);
        return app ? app.get_id() : '';
    }

    _recordFocus() {
        if (this._paused())
            return;
        const app = this._appId(global.display.focus_window);
        if (!app)
            return;
        const dir = this._learnDir();
        GLib.mkdir_with_parents(dir, 0o755);
        GLib.file_set_contents(GLib.build_filenamev([dir, 'focus-app']), app);
    }

    _onAppState(app) {
        if (!app)
            return;
        const id = app.get_id();
        if (!id)
            return;
        const state = app.get_state();
        if (state === Shell.AppState.STOPPED) {
            this._running.delete(id);
            return;
        }
        if (state !== Shell.AppState.STARTING && state !== Shell.AppState.RUNNING)
            return;
        if (this._running.has(id))
            return;
        this._running.add(id);
        this._appendLaunch(id);
    }

    _appendLaunch(app) {
        if (this._paused())
            return;
        const dir = this._learnDir();
        GLib.mkdir_with_parents(dir, 0o755);
        const path = GLib.build_filenamev([dir, 'launches.jsonl']);
        const file = Gio.File.new_for_path(path);
        const stream = file.append_to(Gio.FileCreateFlags.NONE, null);
        stream.write_all(app + '\n', null);
        stream.close(null);
    }
}
