import { setDefaultThemePreset } from './themeConfig';
import { setDefaultLayoutMode } from './layoutConfig';
import { setDefaultMenuMode } from './menuConfig';

export const UI_THEME_PRESET_KEY = 'sys.ui.theme-preset';
export const UI_TABS_ENABLED_KEY = 'sys.ui.tabs-enabled';
export const UI_MENU_MODE_KEY = 'sys.ui.menu-mode';

export function applyServerUiDefaults(config?: Record<string, unknown> | null) {
    if (!config) return;

    const preset = config[UI_THEME_PRESET_KEY];
    if (typeof preset === 'string') {
        setDefaultThemePreset(preset);
    }

    const tabsEnabled = config[UI_TABS_ENABLED_KEY];
    if (typeof tabsEnabled === 'boolean') {
        setDefaultLayoutMode(tabsEnabled ? 'tabs' : 'single');
    }

    const menuMode = config[UI_MENU_MODE_KEY];
    if (menuMode === 'side' || menuMode === 'top' || menuMode === 'top_side') {
        setDefaultMenuMode(menuMode);
    }
}
