import axios from "axios";
import {EventBus} from "./EventBus";

/**
 * 认证相关的业务码与登录失效处理。
 * 登录失效文案统一取后端 401 响应体的 message。
 */
export const AuthErrorCode = {
    /** 未登录或登录失效，与 HTTP 401 一致 */
    UNAUTHORIZED: 401,
    /** 并发会话超限，登录被阻止；响应 data 为清理票据 */
    SESSION_LIMIT_BLOCKED: 10005,
} as const;

/** loginExpired 事件载荷 */
export interface LoginExpiredPayload {
    /** 提示文案，来自后端 401 响应体的 message */
    message?: string;
}

/** 是否为登录失效：HTTP 401 或业务码 401 */
export function isLoginExpired(code?: number): boolean {
    return code === AuthErrorCode.UNAUTHORIZED;
}

/**
 * 从 AxiosError / AjaxResult / AjaxError 中读取后端下发的登录失效文案。
 * 后端未提供（如代理返回的 HTML 401 页）时返回 undefined，由调用方兜底。
 */
export function resolveLoginExpiredMessage(e: unknown): string | undefined {
    const data = (axios.isAxiosError(e) ? e.response?.data : e) as {message?: unknown} | undefined;
    return typeof data?.message === 'string' && data.message ? data.message : undefined;
}

/** 广播 loginExpired，交由全局登录失效弹窗统一提示 */
export function emitLoginExpired(message?: string): void {
    const payload: LoginExpiredPayload = {message};
    EventBus.emit('loginExpired', payload);
}
