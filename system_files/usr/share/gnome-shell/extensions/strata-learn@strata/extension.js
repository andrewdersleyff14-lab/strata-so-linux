import GLib from 'gi://GLib';
import Gio from 'gi://Gio';
import Shell from 'gi://Shell';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class StrataLearnExtension extends Extension {
    enable() {
        this._focus = global.display.connect('notify::focus-window', () => this._recordFocus());
        this._created = global.display.connect('window-created', (_display, win) => this._recordLaunch(win));
        this._recordFocus();
    }

    disable() {
        if (this._focus) {
            global.display.disconnect(this._focus);
            this._focus = 0;
        }
        if (this._created) {
            global.display.disconnect(this._created);
            this._created = 0;
        }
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

    _recordLaunch(win) {
        if (this._paused())
            return;
        const app = this._appId(win);
        if (!app)
            return;
        const dir = this._learnDir();
        GLib.mkdir_with_parents(dir, 0o755);
        const path = GLib.build_filenamev([dir, 'launches.jsonl']);
        const file = Gio.File.new_for_path(path);
        let previous = '';
        try {
            const [ok, bytes] = file.load_contents(null);
            if (ok)
                previous = new TextDecoder().decode(bytes);
        } catch (_error) {
            previous = '';
        }
        GLib.file_set_contents(path, previous + app + '\n');
    }
}
