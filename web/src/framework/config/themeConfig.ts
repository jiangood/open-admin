import { theme } from 'antd';
import type { ThemeConfig } from 'antd';
import { EventBus } from '../utils/EventBus';

const { getDesignToken } = theme;

export type ThemeMode = 'light' | 'dark';

export interface ThemeColors {
    colorPrimary?: string;
    colorSuccess?: string;
    colorWarning?: string;
    colorError?: string;
    colorInfo?: string;
    colorBgLayout?: string;
    darkColorBgLayout?: string;
    siderBg?: string;
    siderSubBg?: string;
    siderHoverBg?: string;
    siderTriggerBg?: string;
}

export interface ThemePreset {
    key: string;
    name: string;
    colors: ThemeColors;
}

export type ThemeDensity = 'default' | 'compact';
export type ThemeRadius = 'sharp' | 'default' | 'round';

export interface ThemeDensityPreset {
    key: ThemeDensity;
    name: string;
    compact?: boolean;
    token?: Record<string, unknown>;
}

export interface ThemeRadiusPreset {
    key: ThemeRadius;
    name: string;
    token: Record<string, unknown>;
}

export const DEFAULT_COLORS: ThemeColors = {
    colorPrimary: '#1677ff',
    colorSuccess: '#52c41a',
    colorWarning: '#faad14',
    colorError: '#ff4d4f',
    colorInfo: '#1677ff',
    colorBgLayout: '#f5f5f5',
};

export const DEFAULT_PRESET_KEY = 'antd';

export const DEFAULT_SIDER_BG = '#001529';
export const DEFAULT_SIDER_TRIGGER_BG = '#002140';

export const DENSITY_PRESETS: ThemeDensityPreset[] = [
    { key: 'default', name: '默认' },
    {
        key: 'compact',
        name: '紧凑',
        compact: true,
        token: { sizeUnit: 4, sizeStep: 4, controlHeight: 28, fontSize: 13 },
    },
];

export const DEFAULT_DENSITY_KEY: ThemeDensity = 'default';

export const RADIUS_PRESETS: ThemeRadiusPreset[] = [
    { key: 'default', name: '默认', token: { borderRadius: 6 } },
    { key: 'sharp', name: '直角', token: { borderRadius: 0 } },
    { key: 'round', name: '圆润', token: { borderRadius: 10 } },
];

export const DEFAULT_RADIUS_KEY: ThemeRadius = 'default';

export const THEME_PRESETS: ThemePreset[] = [
    {
        key: 'antd',
        name: 'Ant Design 默认',
        colors: {},
    },
    {
        key: 'graphite',
        name: '石墨灰',
        colors: {
            colorPrimary: '#2f3542',
            siderBg: '#1B2026',
            siderSubBg: '#1B2026',
            siderTriggerBg: '#141A20',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'indigo',
        name: '靛蓝',
        colors: {
            colorPrimary: '#4f46e5',
            siderBg: '#1E1B4B',
            siderSubBg: '#1E1B4B',
            siderTriggerBg: '#17143C',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'purple',
        name: '紫罗兰',
        colors: {
            colorPrimary: '#722ed1',
            siderBg: '#1E1440',
            siderSubBg: '#1E1440',
            siderTriggerBg: '#170F31',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'pink',
        name: '樱花粉',
        colors: {
            colorPrimary: '#eb2f96',
            siderBg: '#2B1024',
            siderSubBg: '#2B1024',
            siderTriggerBg: '#200B1A',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'red',
        name: '中国红',
        colors: {
            colorPrimary: '#cf1322',
            siderBg: '#2A1418',
            siderSubBg: '#2A1418',
            siderTriggerBg: '#201014',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'orange',
        name: '暖橙',
        colors: {
            colorPrimary: '#d46b08',
            siderBg: '#2A1D10',
            siderSubBg: '#2A1D10',
            siderTriggerBg: '#20160C',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'green',
        name: '翠竹',
        colors: {
            colorPrimary: '#389e0d',
            siderBg: '#10291A',
            siderSubBg: '#10291A',
            siderTriggerBg: '#0B1E13',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
    {
        key: 'cyan',
        name: '青碧',
        colors: {
            colorPrimary: '#13c2c2',
            siderBg: '#0C2E2E',
            siderSubBg: '#0C2E2E',
            siderTriggerBg: '#082222',
            siderHoverBg: 'rgba(255,255,255,0.06)',
        },
    },
];

const THEME_MODE_KEY = 'oa-theme-mode';
const THEME_PRESET_KEY = 'oa-theme-preset';
const THEME_DENSITY_KEY = 'oa-theme-density';
const THEME_RADIUS_KEY = 'oa-theme-radius';

let businessColors: Partial<ThemeColors> | null = null;
let defaultPresetKey: string = DEFAULT_PRESET_KEY;
let presetKey: string = readStoredPreset();
let densityKey: ThemeDensity = readStoredDensity();
let radiusKey: ThemeRadius = readStoredRadius();
let currentMode: ThemeMode = readStoredMode();
let cachedConfig: ThemeConfig | null = null;
let cachedSiderConfig: ThemeConfig | null = null;
let cachedToken: Record<string, unknown> | null = null;

function readStoredMode(): ThemeMode {
    if (typeof window === 'undefined') return 'light';
    try {
        return localStorage.getItem(THEME_MODE_KEY) === 'dark' ? 'dark' : 'light';
    } catch {
        return 'light';
    }
}

function readStoredPresetKey(): string | null {
    if (typeof window === 'undefined') return null;
    try {
        const key = localStorage.getItem(THEME_PRESET_KEY);
        if (key && THEME_PRESETS.some(p => p.key === key)) return key;
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }
    return null;
}

function readStoredPreset(): string {
    return readStoredPresetKey() ?? DEFAULT_PRESET_KEY;
}

export function hasStoredPreset(): boolean {
    return readStoredPresetKey() !== null;
}

function persistPreset(key: string) {
    if (typeof window === 'undefined') return;
    try {
        localStorage.setItem(THEME_PRESET_KEY, key);
    } catch {
        // 忽略
    }
}

function readStoredDensity(): ThemeDensity {
    if (typeof window === 'undefined') return DEFAULT_DENSITY_KEY;
    try {
        const key = localStorage.getItem(THEME_DENSITY_KEY);
        if (key && DENSITY_PRESETS.some(p => p.key === key)) return key as ThemeDensity;
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }
    return DEFAULT_DENSITY_KEY;
}

function readStoredRadius(): ThemeRadius {
    if (typeof window === 'undefined') return DEFAULT_RADIUS_KEY;
    try {
        const key = localStorage.getItem(THEME_RADIUS_KEY);
        if (key && RADIUS_PRESETS.some(p => p.key === key)) return key as ThemeRadius;
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }
    return DEFAULT_RADIUS_KEY;
}

function writeStored(key: string, value: string) {
    if (typeof window === 'undefined') return;
    try {
        localStorage.setItem(key, value);
    } catch {
        // 忽略
    }
}

function removeStored(key: string) {
    if (typeof window === 'undefined') return;
    try {
        localStorage.removeItem(key);
    } catch {
        // 忽略
    }
}

function getActiveDensity(): ThemeDensityPreset | undefined {
    return DENSITY_PRESETS.find(p => p.key === densityKey);
}

function getActiveRadius(): ThemeRadiusPreset | undefined {
    return RADIUS_PRESETS.find(p => p.key === radiusKey);
}

function getMergedSizeToken(): Record<string, unknown> {
    return {
        ...(getActiveDensity()?.token || {}),
        ...(getActiveRadius()?.token || {}),
    };
}

function getActivePreset(): ThemePreset | undefined {
    return THEME_PRESETS.find(p => p.key === presetKey);
}

function getMergedColors(): ThemeColors {
    return {
        ...DEFAULT_COLORS,
        ...(businessColors || {}),
        ...(getActivePreset()?.colors || {}),
    };
}

function resolveBgLayout(mode: ThemeMode): string | undefined {
    if (mode === 'dark') {
        return businessColors?.darkColorBgLayout ?? getActivePreset()?.colors.darkColorBgLayout;
    }
    return getMergedColors().colorBgLayout;
}

let warnedBgLayoutIgnored = false;

function warnIfBgLayoutIgnored() {
    if (warnedBgLayoutIgnored || currentMode !== 'dark') return;
    if (businessColors?.colorBgLayout == null || businessColors.darkColorBgLayout != null) return;
    warnedBgLayoutIgnored = true;
    console.warn('[open-admin] 暗色模式下 colors.colorBgLayout 不生效，请改用 colors.darkColorBgLayout 指定暗色页面底色。');
}

function invalidate() {
    cachedConfig = null;
    cachedToken = null;
    cachedSiderConfig = null;
}

function buildAlgorithm(): ThemeConfig['algorithm'] {
    const algorithms = [currentMode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm];
    if (getActiveDensity()?.compact) {
        algorithms.push(theme.compactAlgorithm);
    }
    return algorithms;
}

function buildConfig(): ThemeConfig {
    const merged = getMergedColors();
    const algorithm = buildAlgorithm();
    const token: Record<string, unknown> = {
        ...getMergedSizeToken(),
        colorPrimary: merged.colorPrimary,
        colorSuccess: merged.colorSuccess,
        colorWarning: merged.colorWarning,
        colorError: merged.colorError,
        colorInfo: merged.colorInfo,
    };
    // 避免业务按浅色习惯传入的浅灰把暗色页面染成浅底。
    const bgLayout = resolveBgLayout(currentMode);
    if (bgLayout != null) {
        token.colorBgLayout = bgLayout;
    }

    const resolved = getDesignToken({ token, algorithm } as ThemeConfig);
    const components: Record<string, unknown> = {
        Layout: { headerBg: resolved.colorBgContainer, triggerHeight: 32 },
    };

    return { token, algorithm, components } as ThemeConfig;
}

export function getSiderThemeConfig(): ThemeConfig {
    if (cachedSiderConfig) return cachedSiderConfig;

    const merged = getMergedColors();
    const token: Record<string, unknown> = {
        ...getMergedSizeToken(),
        colorPrimary: merged.colorPrimary,
    };
    const layout: Record<string, unknown> = {};
    const menu: Record<string, unknown> = {
        darkItemSelectedBg: merged.colorPrimary,
    };

    if (merged.siderBg) {
        layout.siderBg = merged.siderBg;
        menu.darkItemBg = merged.siderBg;
        menu.darkSubMenuItemBg = merged.siderSubBg || merged.siderBg;
        menu.darkItemHoverBg = merged.siderHoverBg || 'rgba(255,255,255,0.06)';
    }
    if (merged.siderTriggerBg) {
        layout.triggerBg = merged.siderTriggerBg;
    }

    const siderAlgorithms = [theme.darkAlgorithm];
    if (getActiveDensity()?.compact) {
        siderAlgorithms.push(theme.compactAlgorithm);
    }

    cachedSiderConfig = {
        algorithm: siderAlgorithms,
        inherit: true,
        token,
        components: { Layout: layout, Menu: menu },
    } as ThemeConfig;
    return cachedSiderConfig;
}

function setVar(el: HTMLElement, name: string, value: unknown) {
    if (value == null) return;
    el.style.setProperty(name, String(value));
}

function setPxVar(el: HTMLElement, name: string, value: unknown) {
    if (value == null) return;
    const str = typeof value === 'number' ? `${value}px` : String(value);
    el.style.setProperty(name, str);
}

function syncCssVars(token: Record<string, unknown>) {
    if (typeof document === 'undefined') return;
    const merged = getMergedColors();
    const el = document.documentElement;
    setVar(el, '--primary-color', token.colorPrimary);
    setVar(el, '--primary-color-hover', token.colorPrimaryHover || token.colorPrimary);
    setVar(el, '--oa-color-bg-container', token.colorBgContainer);
    setVar(el, '--oa-color-bg-layout', token.colorBgLayout);
    setVar(el, '--oa-color-border', token.colorBorderSecondary ?? token.colorBorder);
    setVar(el, '--oa-color-text', token.colorText);
    setVar(el, '--oa-color-text-secondary', token.colorTextSecondary);
    setVar(el, '--oa-color-text-tertiary', token.colorTextTertiary);
    setVar(el, '--oa-color-fill', token.colorFillTertiary);
    setVar(el, '--oa-color-fill-quaternary', token.colorFillQuaternary);
    setVar(el, '--oa-color-primary-bg', token.colorPrimaryBg);
    setVar(el, '--oa-color-error', token.colorError);
    setPxVar(el, '--oa-border-radius', token.borderRadius);
    setPxVar(el, '--oa-control-height', token.controlHeight);
    setPxVar(el, '--oa-font-size', token.fontSize);
    setVar(el, '--oa-sider-bg', merged.siderBg || DEFAULT_SIDER_BG);
    setVar(el, '--oa-sider-text', 'rgba(255,255,255,0.85)');
    setVar(el, '--oa-sider-hover-bg', merged.siderHoverBg || 'transparent');
    setVar(el, '--oa-sider-trigger-bg', merged.siderTriggerBg || DEFAULT_SIDER_TRIGGER_BG);
    el.dataset.oaTheme = currentMode;
    el.style.colorScheme = currentMode;
}

export function setThemeColors(colors?: Partial<ThemeColors>) {
    businessColors = colors || null;
    invalidate();
    syncCssVars(getToken());
    warnIfBgLayoutIgnored();
}

export function getThemeConfig(): ThemeConfig {
    if (!cachedConfig) {
        cachedConfig = buildConfig();
    }
    return cachedConfig;
}

export function getToken(): ThemeColors & Record<string, unknown> {
    if (!cachedToken) {
        cachedToken = getDesignToken(getThemeConfig()) as unknown as Record<string, unknown>;
    }
    return cachedToken as ThemeColors & Record<string, unknown>;
}

export function getThemeMode(): ThemeMode {
    return currentMode;
}

export function applyThemePreset(key: string) {
    if (!THEME_PRESETS.some(p => p.key === key)) return;
    presetKey = key;
    persistPreset(key);
    invalidate();
    syncCssVars(getToken());
    EventBus.emit('themeChange', currentMode);
}

export function getActivePresetKey(): string {
    return presetKey;
}

export function getDefaultPresetKey(): string {
    return defaultPresetKey;
}

export function setDefaultThemePreset(key: string) {
    if (!THEME_PRESETS.some(p => p.key === key)) return;
    defaultPresetKey = key;
    if (hasStoredPreset() || presetKey === key) return;

    presetKey = key;
    invalidate();
    syncCssVars(getToken());
    EventBus.emit('themeChange', currentMode);
}

export function applyDensityPreset(key: ThemeDensity) {
    if (!DENSITY_PRESETS.some(p => p.key === key)) return;
    densityKey = key;
    writeStored(THEME_DENSITY_KEY, key);
    invalidate();
    syncCssVars(getToken());
    EventBus.emit('themeChange', currentMode);
}

export function getActiveDensityKey(): ThemeDensity {
    return densityKey;
}

export function applyRadiusPreset(key: ThemeRadius) {
    if (!RADIUS_PRESETS.some(p => p.key === key)) return;
    radiusKey = key;
    writeStored(THEME_RADIUS_KEY, key);
    invalidate();
    syncCssVars(getToken());
    EventBus.emit('themeChange', currentMode);
}

export function getActiveRadiusKey(): ThemeRadius {
    return radiusKey;
}

export function resetUserTheme() {
    presetKey = defaultPresetKey;
    densityKey = DEFAULT_DENSITY_KEY;
    radiusKey = DEFAULT_RADIUS_KEY;
    currentMode = 'light';
    removeStored(THEME_PRESET_KEY);
    writeStored(THEME_DENSITY_KEY, densityKey);
    writeStored(THEME_RADIUS_KEY, radiusKey);
    writeStored(THEME_MODE_KEY, currentMode);
    invalidate();
    syncCssVars(getToken());
    EventBus.emit('themeChange', currentMode);
}

export function setThemeMode(mode: ThemeMode) {
    if (currentMode === mode) return;
    currentMode = mode;
    if (typeof window !== 'undefined') {
        try {
            localStorage.setItem(THEME_MODE_KEY, mode);
        } catch {
            // 隐私模式下 localStorage 不可用，忽略
        }
    }
    invalidate();
    syncCssVars(getToken());
    warnIfBgLayoutIgnored();
    EventBus.emit('themeChange', mode);
}

export function toggleThemeMode(): ThemeMode {
    const next: ThemeMode = currentMode === 'dark' ? 'light' : 'dark';
    setThemeMode(next);
    return next;
}
