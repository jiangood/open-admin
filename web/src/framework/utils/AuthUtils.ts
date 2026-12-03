import axios from "axios";
import {EventBus} from "./EventBus";

export const AuthErrorCode = {
    UNAUTHORIZED: 401,
    SESSION_LIMIT_BLOCKED: 10005,
} as const;

export interface LoginExpiredPayload {
    message?: string;
}

export function isLoginExpired(code?: number): boolean {
    return code === AuthErrorCode.UNAUTHORIZED;
}

export function resolveLoginExpiredMessage(e: unknown): string | undefined {
    const data = (axios.isAxiosError(e) ? e.response?.data : e) as {message?: unknown} | undefined;
    return typeof data?.message === 'string' && data.message ? data.message : undefined;
}

export function emitLoginExpired(message?: string): void {
    const payload: LoginExpiredPayload = {message};
    EventBus.emit('loginExpired', payload);
}
