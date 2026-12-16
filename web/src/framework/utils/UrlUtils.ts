import {StringUtils} from './StringUtils';
import {getApiBaseUrl} from './ApiConfig';

export class UrlUtils {
    static getParams(url: string | null = null): Record<string, string> {
        let targetUrl: string;
        if (url === null || url === undefined) {
            targetUrl = location.href;
        } else {
            targetUrl = url;
        }

        if (!StringUtils.contains(targetUrl, '?')) return {};
        const search = StringUtils.subAfter(targetUrl, '?');
        const params = new URLSearchParams(search);
        const result: Record<string, string> = {};
        for (const [key, value] of params.entries()) {
            result[key] = value;
        }
        return result;
    }

    static getPathname(url: string | null | undefined): string | null {
        if (!url) return null;
        return StringUtils.subBefore(url, '?');
    }

    static paramsToSearch(params: Record<string, string | number | boolean | null | undefined> | null | undefined): string {
        if (!params) return "";
        const search = new URLSearchParams();
        for (const k in params) {
            if (Object.hasOwn(params, k)) {
                const v = params[k];
                if (v !== null && v !== undefined) {
                    search.append(k, String(v));
                }
            }
        }
        return search.toString();
    }

    static setParam(url: string, key: string, value: string | number | boolean | null | undefined): string {
        const currentParams = this.getParams(url);
        if (value === null || value === undefined) {
            delete currentParams[key];
        } else {
            currentParams[key] = String(value);
        }
        const pathname = this.getPathname(url);
        const newSearch = this.paramsToSearch(currentParams);
        if (newSearch.length > 0) {
            return `${pathname}?${newSearch}`;
        }
        return pathname || url;
    }

    static getWebsocketBaseUrl(): string {
        const base = getApiBaseUrl();
        if (/^https?:\/\//i.test(base)) {
            try {
                const url = new URL(base);
                const protocol = url.protocol === 'http:' ? 'ws:' : 'wss:';
                return `${protocol}//${url.host}`;
            } catch {
                /* 非法地址回退当前 origin */
            }
        }
        const protocol = location.protocol === 'http:' ? 'ws:' : 'wss:';
        return `${protocol}//${location.host}`;
    }

    static toWebsocketUrl(path: string): string {
        const resolved = UrlUtils.contextPath(path);
        if (/^https?:\/\//i.test(resolved)) return resolved.replace(/^http/i, 'ws');
        return UrlUtils.getWebsocketBaseUrl() + resolved;
    }

    static contextPath(path: string): string {
        const base = getApiBaseUrl();
        if (base === '/' || base === '') return path;
        return base.replace(/\/+$/, '') + path;
    }
}
