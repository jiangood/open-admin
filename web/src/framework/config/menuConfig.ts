import { EventBus } from '../utils/EventBus';

export type MenuMode = 'side' | 'top' | 'top_side';

const MENU_MODE_KEY = 'oa-menu-mode';

export const DEFAULT_MENU_MODE: MenuMode = 'top_side';

const MENU_MODES: MenuMode[] = ['side', 'top', 'top_side'];

function readStoredMenuMode(): MenuMode | null {
    if (typeof window === 'undefined') return null;
    try {
        const mode = localStorage.getItem(MENU_MODE_KEY);
        if (mode && MENU_MODES.includes(mode as MenuMode)) return mode as MenuMode;
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }
    return null;
}

export function hasStoredMenuMode(): boolean {
    return readStoredMenuMode() !== null;
}

function removeStoredMenuMode() {
    if (typeof window === 'undefined') return;
    try {
        localStorage.removeItem(MENU_MODE_KEY);
    } catch {
        // 忽略
    }
}

let defaultMenuMode: MenuMode = DEFAULT_MENU_MODE;

let currentMenuMode: MenuMode = readStoredMenuMode() ?? DEFAULT_MENU_MODE;

export function getMenuMode(): MenuMode {
    return currentMenuMode;
}

export function getDefaultMenuMode(): MenuMode {
    return defaultMenuMode;
}

export function setDefaultMenuMode(mode: MenuMode) {
    if (!MENU_MODES.includes(mode)) return;
    defaultMenuMode = mode;
    if (hasStoredMenuMode() || currentMenuMode === mode) return;

    currentMenuMode = mode;
    EventBus.emit('menuModeChange', mode);
}

export function setMenuMode(mode: MenuMode) {
    if (!MENU_MODES.includes(mode) || currentMenuMode === mode) return;
    currentMenuMode = mode;
    if (typeof window !== 'undefined') {
        try {
            localStorage.setItem(MENU_MODE_KEY, mode);
        } catch {
            // 忽略
        }
    }
    EventBus.emit('menuModeChange', mode);
}

export function resetMenuMode() {
    removeStoredMenuMode();
    if (currentMenuMode === defaultMenuMode) return;

    currentMenuMode = defaultMenuMode;
    EventBus.emit('menuModeChange', currentMenuMode);
}
