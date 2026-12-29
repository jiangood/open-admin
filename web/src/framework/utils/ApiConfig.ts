export const API_BASE = '/api';

export function getApiBaseUrl(): string {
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
    return typeof window !== 'undefined' ? window.location.origin : '';
}
