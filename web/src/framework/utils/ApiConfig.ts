export const API_BASE = '/api';

export function getApiBaseUrl(): string {
    return API_BASE;
}

export function getApiOrigin(): string {
    return typeof window !== 'undefined' ? window.location.origin : '';
}
