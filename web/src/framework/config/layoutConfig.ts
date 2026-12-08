import { EventBus } from '../utils/EventBus';

export type LayoutMode = 'tabs' | 'single';

const LAYOUT_MODE_KEY = 'oa-layout-tabs';

export const DEFAULT_LAYOUT_MODE: LayoutMode = 'tabs';

const LAYOUT_MODES: LayoutMode[] = ['tabs', 'single'];

function readStoredLayoutMode(): LayoutMode | null {
    if (typeof window === 'undefined') return null;
    try {
        const mode = localStorage.getItem(LAYOUT_MODE_KEY);
        if (mode && LAYOUT_MODES.includes(mode as LayoutMode)) return mode as LayoutMode;
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }
    return null;
}

export function hasStoredLayoutMode(): boolean {
    return readStoredLayoutMode() !== null;
}

function removeStoredLayoutMode() {
    if (typeof window === 'undefined') return;
    try {
        localStorage.removeItem(LAYOUT_MODE_KEY);
    } catch {
        // 忽略
    }
}

let defaultLayoutMode: LayoutMode = DEFAULT_LAYOUT_MODE;

let currentLayoutMode: LayoutMode = readStoredLayoutMode() ?? DEFAULT_LAYOUT_MODE;

function isMobileViewport(): boolean {
    if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
    return window.matchMedia('(max-width: 768px)').matches;
}

export function getLayoutMode(): LayoutMode {
    if (isMobileViewport()) return 'single';
    return currentLayoutMode;
}

export function getDefaultLayoutMode(): LayoutMode {
    return defaultLayoutMode;
}

export function setDefaultLayoutMode(mode: LayoutMode) {
    if (!LAYOUT_MODES.includes(mode)) return;
    defaultLayoutMode = mode;
    if (hasStoredLayoutMode() || currentLayoutMode === mode) return;

    currentLayoutMode = mode;
    EventBus.emit('layoutChange', mode);
}

export function setLayoutMode(mode: LayoutMode) {
    if (!LAYOUT_MODES.includes(mode) || currentLayoutMode === mode) return;
    currentLayoutMode = mode;
    if (typeof window !== 'undefined') {
        try {
            localStorage.setItem(LAYOUT_MODE_KEY, mode);
        } catch {
            // 忽略
        }
    }
    EventBus.emit('layoutChange', mode);
}

export function toggleLayoutMode(): LayoutMode {
    const next: LayoutMode = currentLayoutMode === 'tabs' ? 'single' : 'tabs';
    setLayoutMode(next);
    return next;
}

export function resetLayoutMode() {
    removeStoredLayoutMode();
    if (currentLayoutMode === defaultLayoutMode) return;

    currentLayoutMode = defaultLayoutMode;
    EventBus.emit('layoutChange', currentLayoutMode);
}
