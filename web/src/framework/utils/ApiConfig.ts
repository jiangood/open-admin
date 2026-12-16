declare global {
    interface Window {
        __OPEN_ADMIN_API_BASE__?: string;
    }
}

export function getApiBaseUrl(): string {
    if (typeof window !== 'undefined') {
        const runtime = window.__OPEN_ADMIN_API_BASE__;
        if (typeof runtime === 'string' && runtime.trim()) {
            return runtime.trim().replace(/\/+$/, '');
        }
    }
    return import.meta.env.VITE_SERVER_SERVLET_CONTEXT_PATH || '';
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
