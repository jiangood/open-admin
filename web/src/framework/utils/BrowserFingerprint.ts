
export const BROWSER_FINGERPRINT_HEADER = 'X-Browser-Fingerprint';

const STORAGE_KEY = 'oa-browser-fingerprint';

let cachedFingerprint: string | null = null;

function canvasSignature(): string {
    try {
        const canvas = document.createElement('canvas');
        canvas.width = 220;
        canvas.height = 40;
        const ctx = canvas.getContext('2d');
        if (!ctx) {
            return '';
        }
        ctx.textBaseline = 'top';
        ctx.font = '14px Arial';
        ctx.fillStyle = '#f60';
        ctx.fillRect(100, 1, 62, 20);
        ctx.fillStyle = '#069';
        ctx.fillText('open-admin-fingerprint', 2, 15);
        ctx.fillStyle = 'rgba(102, 204, 0, 0.7)';
        ctx.fillText('open-admin-fingerprint', 4, 17);
        return canvas.toDataURL();
    } catch {
        return '';
    }
}

function collectFeatures(): string {
    const nav = navigator;
    const scr = typeof screen === 'undefined' ? null : screen;
    const timeZone = typeof Intl === 'undefined'
        ? ''
        : Intl.DateTimeFormat().resolvedOptions().timeZone;

    const parts = [
        nav.userAgent,
        nav.language,
        (nav.languages || []).join(','),
        nav.platform,
        String(nav.hardwareConcurrency ?? ''),
        String(nav.maxTouchPoints ?? ''),
        scr ? `${scr.width}x${scr.height}x${scr.colorDepth}x${scr.pixelDepth}` : '',
        String(window.devicePixelRatio ?? ''),
        timeZone,
        canvasSignature(),
    ];
    return parts.join('|');
}

function hash(input: string): string {
    let h1 = 0xdeadbeef;
    let h2 = 0x41c6ce57;
    for (let i = 0; i < input.length; i++) {
        const ch = input.charCodeAt(i);
        h1 = Math.imul(h1 ^ ch, 2654435761);
        h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return (h2 >>> 0).toString(16).padStart(8, '0') + (h1 >>> 0).toString(16).padStart(8, '0');
}

export function getBrowserFingerprint(): string {
    if (cachedFingerprint) {
        return cachedFingerprint;
    }
    if (typeof window === 'undefined' || typeof navigator === 'undefined') {
        return '';
    }

    try {
        const stored = localStorage.getItem(STORAGE_KEY);
        if (stored) {
            cachedFingerprint = stored;
            return stored;
        }
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }

    let fingerprint = '';
    try {
        fingerprint = hash(collectFeatures());
    } catch (e) {
        console.warn('[BrowserFingerprint] 计算浏览器指纹失败', e);
    }
    if (!fingerprint) {
        fingerprint = Math.random().toString(16).slice(2).padEnd(16, '0').slice(0, 16);
    }

    cachedFingerprint = fingerprint;
    try {
        localStorage.setItem(STORAGE_KEY, fingerprint);
    } catch {
        // 隐私模式下 localStorage 不可用，忽略
    }
    return fingerprint;
}
