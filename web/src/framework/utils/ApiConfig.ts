export const API_BASE = '/api';

declare global {
    interface Window {
        __OPEN_ADMIN_API_BASE__?: string;
    }
}

function normalizeRuntimeBase(raw: string): string {
    const base = raw.trim().replace(/\/+$/, '');
    if (!base) return API_BASE;
    if (/^https?:\/\//i.test(base)) {
        try {
            const url = new URL(base);
            const pathname = url.pathname.replace(/\/+$/, '');
            if (!pathname) return url.origin + API_BASE;
            return base;
        } catch {
            return base;
        }
    }
    if (base === '/') return API_BASE;
    return base;
}

export function getApiBaseUrl(): string {
    if (typeof window !== 'undefined') {
        const runtime = window.__OPEN_ADMIN_API_BASE__;
        if (typeof runtime === 'string' && runtime.trim()) {
            return normalizeRuntimeBase(runtime);
        }
    }
    return API_BASE;
}

export function apiPath(path: string): string {
    if (/^[a-z][a-z\d+\-.]*:\/\//i.test(path)) return path;
    let suffix = path.startsWith('/') ? path : '/' + path;
    if (suffix === API_BASE || suffix.startsWith(API_BASE + '/')) {
        suffix = suffix.slice(API_BASE.length) || '/';
    }
    return suffix;
}

export function apiUrl(path: string): string {
    if (/^[a-z][a-z\d+\-.]*:\/\//i.test(path)) return path;
    const base = getApiBaseUrl().replace(/\/+$/, '');
    return base + apiPath(path);
}

export function getApiOrigin(): string {
    const base = getApiBaseUrl();
    if (/^https?:\/\//i.test(base)) {
        try {
            return new URL(base).origin;
        } catch {
            /* 非法地址回退当前 origin */
        }
    }
    return typeof window !== 'undefined' ? window.location.origin : '';
}
