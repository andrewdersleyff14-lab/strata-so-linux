import GLib from 'gi://GLib';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

export default class StrataLearnExtension extends Extension {
    enable() {
        this._handler = global.display.connect('notify::focus-window', () => this._record());
        this._record();
    }

    disable() {
        if (this._handler) {
            global.display.disconnect(this._handler);
            this._handler = 0;
        }
    }

    _record() {
        const win = global.display.focus_window;
        if (!win)
            return;
        const app = win.get_wm_class() || '';
        if (!app)
            return;
        const dir = GLib.build_filenamev([GLib.get_home_dir(), '.local', 'share', 'strata-learn']);
        GLib.mkdir_with_parents(dir, 0o755);
        const path = GLib.build_filenamev([dir, 'focus-app']);
        GLib.file_set_contents(path, app);
    }
}
