import axios from "axios";
import type {AxiosProgressEvent, AxiosRequestConfig} from "axios";
import qs from 'qs';
import {AuthErrorCode, emitLoginExpired, isLoginExpired, resolveLoginExpiredMessage} from "./AuthUtils";
import {getMessageApi} from "./MessageApi";
import {BROWSER_FINGERPRINT_HEADER, getBrowserFingerprint} from "./BrowserFingerprint";

export interface AjaxError {
    code?: number | string;
    message: string;
    data?: unknown;
}

export interface AjaxBody<T = unknown> {
    success: boolean;
    code: number;
    data: T;
    message?: string;
    traceId?: string;
    [key: string]: unknown;
}

export interface RequestOptions {
    headers?: AxiosRequestConfig['headers'];
    autoShowErrorMessage?: boolean;
    toastError?: boolean;
}

interface AjaxSettings {
    url: string;
    method?: 'GET' | 'POST';
    params?: unknown;
    data?: unknown;
    headers?: AxiosRequestConfig['headers'];
    autoShowErrorMessage?: boolean;
    toastError?: boolean;
}

interface DownloadSettings {
    url: string;
    method?: 'GET' | 'POST';
    params?: unknown;
    data?: unknown;
    fileName?: string;
    onDownloadProgress?: (progress: {loaded: number; total: number}) => void;
    autoShowErrorMessage?: boolean;
    toastError?: boolean;
}

const axiosInstance = axios.create({
    baseURL: import.meta.env.VITE_SERVER_SERVLET_CONTEXT_PATH,
    withCredentials: true,
    headers: {'Content-Type': 'application/json'},
    paramsSerializer: (params: Record<string, unknown>) => qs.stringify(params, {indices: false})
});

axiosInstance.interceptors.request.use((config) => {
    const fingerprint = getBrowserFingerprint();
    if (fingerprint) {
        config.headers.set(BROWSER_FINGERPRINT_HEADER, fingerprint);
    }
    return config;
});

export class HttpClient {
    static ajax<T = unknown>(settings: AjaxSettings): Promise<AjaxBody<T>> {
        const {url, method = 'GET', params, data, headers, autoShowErrorMessage, toastError} = settings;
        return HttpClient.coreRequest<T>({
            url, method, params, data, headers, autoShowErrorMessage: autoShowErrorMessage ?? toastError
        });
    }

    static get<T = unknown>(url: string, params: unknown = null, opts?: RequestOptions): Promise<AjaxBody<T>> {
        return HttpClient.ajax<T>({url, method: 'GET', params, ...opts});
    }

    static post<T = unknown>(url: string, data: unknown = null, params: unknown = null, opts?: RequestOptions): Promise<AjaxBody<T>> {
        return HttpClient.ajax<T>({url, method: 'POST', data, params, ...opts});
    }

    static postForm<T = unknown>(url: string, data: unknown, opts?: RequestOptions): Promise<AjaxBody<T>> {
        return HttpClient.ajax<T>({
            url,
            method: 'POST',
            data: qs.stringify(data),
            headers: {'Content-Type': 'application/x-www-form-urlencoded'},
            ...opts
        });
    }

    static download(settings: DownloadSettings): Promise<Blob> {
        const {url, method = 'GET', params, data, fileName, onDownloadProgress, autoShowErrorMessage: autoShowErrorMessageOpt, toastError} = settings;
        const autoShowErrorMessage = autoShowErrorMessageOpt ?? toastError ?? true;

        return new Promise<Blob>((resolve, reject) => {
            axiosInstance({
                url: HttpClient.prefixUrl(url),
                method,
                params,
                data,
                responseType: 'blob',
                onDownloadProgress: (progressEvent: AxiosProgressEvent) => {
                    if (onDownloadProgress) {
                        onDownloadProgress({loaded: progressEvent.loaded, total: progressEvent.total});
                    }
                }
            }).then((response) => {
                const blob: Blob = response.data;

                if (blob.type.toLowerCase().startsWith('application/json')) {
                    const reader = new FileReader();
                    reader.onerror = () => HttpClient.fail(url, autoShowErrorMessage, reject, {message: '读取下载数据失败'}, '下载失败');
                    reader.onload = () => {
                        try {
                            const rs = JSON.parse(reader.result as string);
                            HttpClient.fail(url, autoShowErrorMessage, reject, rs, '下载失败', rs.code === 401 ? 401 : undefined);
                        } catch {
                            HttpClient.fail(url, autoShowErrorMessage, reject, {message: '解析错误响应失败'}, '下载失败');
                        }
                    };
                    reader.readAsText(blob, 'utf-8');
                    return;
                }

                let filename = fileName;
                if (!filename) {
                    const contentDisposition = response.headers['content-disposition'] || response.headers['Content-Disposition'];
                    if (contentDisposition) {
                        const match = /filename\*?=(?:['"]?)(?:UTF-8''|)(.+?)(?:['"]?$|;)/i.exec(contentDisposition);
                        let parsedName = match?.[1] ? match[1].trim() : 'download.file';
                        try {
                            parsedName = decodeURIComponent(parsedName.replaceAll('"', ''));
                        } catch {
                            parsedName = parsedName.replaceAll('"', '');
                        }
                        filename = parsedName;
                    }
                }

                const objectUrl = window.URL.createObjectURL(new Blob([blob]));
                const link = document.createElement('a');
                link.style.display = 'none';
                link.href = objectUrl;
                link.download = filename || 'download.file';
                document.body.appendChild(link);
                link.click();
                link.remove();
                window.URL.revokeObjectURL(objectUrl);
                resolve(blob);
            }).catch((e: unknown) => {
                HttpClient.fail(url, autoShowErrorMessage, reject, e, '下载失败');
            });
        });
    }

    static errToMsg(e: unknown, defaultMsg = '操作失败'): string {
        if (axios.isAxiosError(e)) {
            const responseData = e.response?.data;
            const status = e.response?.status;
            if (status === 504) return '504 请求后端服务失败';
            if (responseData?.message) return responseData.message;
            if (e.message) return e.message;
            return defaultMsg;
        }
        if (e instanceof Error) return e.message || defaultMsg;
        if (e && typeof e === 'object' && (e as {message?: unknown}).message) return (e as {message: string}).message;
        return defaultMsg;
    }

    private static toAjaxError(e: unknown, defaultMsg = '操作失败'): AjaxError {
        if (e && typeof e === 'object' && typeof (e as {message?: unknown}).message === 'string') {
            const ajaxErr = e as AjaxError;
            return {
                code: ajaxErr.code,
                message: ajaxErr.message,
                data: ajaxErr.data,
            };
        }
        return {message: HttpClient.errToMsg(e, defaultMsg)};
    }

    private static prefixUrl(url: string): string {
        return url.startsWith('admin') ? '/' + url : url;
    }

    private static isPlainObject(data: unknown): data is Record<string, unknown> {
        return data !== null && typeof data === 'object' && !Array.isArray(data);
    }

    private static coreRequest<T = unknown>(settings: AjaxSettings): Promise<AjaxBody<T>> {
        const {url, method, params, data, headers, autoShowErrorMessage: autoShowErrorMessageOpt, toastError} = settings;
        const autoShowErrorMessage = autoShowErrorMessageOpt ?? toastError ?? true;
        const config: AxiosRequestConfig = {url: HttpClient.prefixUrl(url), method, params, data, headers};

        if (typeof FormData !== 'undefined' && data instanceof FormData) {
            config.headers = {...config.headers, 'Content-Type': undefined};
        } else if (method === 'POST' && HttpClient.isPlainObject(data)) {
            const bodyFields = Object.keys(data)
                .filter((key) => data[key] !== undefined)
                .join(',');
            config.headers = {...config.headers, 'X-Body-Fields': bodyFields};
        }

        const promise = new Promise<AjaxBody<T>>((resolve, reject) => {
            axiosInstance(config).then((response) => {
                const body = response.data as AjaxBody<T> | undefined;

                // （axios 默认对 4xx/5xx 直接 reject，这里主要覆盖 2xx 却是非 JSON 的响应；401 分支为自定义 validateStatus 等场景兜底）
                if (body == null || typeof body !== 'object' || body.success === undefined) {
                    HttpClient.fail(url, autoShowErrorMessage, reject, {
                        code: response.status,
                        message: isLoginExpired(response.status) ? '登录过期' : `响应格式错误（HTTP ${response.status}）`,
                    }, '请求失败', response.status);
                    return;
                }

                if (!body.success) {
                    HttpClient.fail(url, autoShowErrorMessage, reject, {
                        code: body.code,
                        message: body.message || '操作失败',
                        data: body.data,
                    }, '请求失败', isLoginExpired(body.code) ? AuthErrorCode.UNAUTHORIZED : undefined);
                    return;
                }
                resolve(body);
            }).catch((e: unknown) => {
                HttpClient.fail(url, autoShowErrorMessage, reject, e);
            });
        });

        // 调用方忽略返回值时兜底，避免 unhandled rejection；await 的调用方仍能正常收到 reject
        promise.catch(() => {});
        return promise;
    }

    private static fail(url: string, autoShowErrorMessage: boolean, reject: (reason?: unknown) => void, e: unknown, label = '请求失败', httpStatus?: number): void {
        const status = httpStatus ?? (axios.isAxiosError(e) ? e.response?.status : undefined);
        if (isLoginExpired(status)) {
            const message = resolveLoginExpiredMessage(e);
            emitLoginExpired(message);
            reject({code: AuthErrorCode.UNAUTHORIZED, message: message ?? '登录过期'});
            return;
        }
        const err = HttpClient.toAjaxError(e);
        if (autoShowErrorMessage) {
            console.warn(`[HttpClient] ${label}: ${url}`, err.message);
            getMessageApi().error(err.message);
        }
        reject(err);
    }
}
