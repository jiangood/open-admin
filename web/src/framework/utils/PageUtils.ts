import {history} from '../router';
import {StringUtils} from "./StringUtils";
import {UrlUtils} from "./UrlUtils";
import {EventBus} from "./EventBus";
import {getPageTitle} from "./TitleUtils";

export const LOGIN_PATH = '/login';

let labelDeprecatedWarned = false;

export function warnDeprecatedPageLabel(): void {
    if (labelDeprecatedWarned) return;
    labelDeprecatedWarned = true;
    console.warn(
        '[open-admin] 检测到已弃用的 _label 参数：该参数已不再生效，请改用页面文件中的 pageMeta.title。'
    );
}

export class PageUtils {
    static redirectToLogin(): void {
        if (PageUtils.currentPathname() === LOGIN_PATH) {
            return;
        }
        const url = PageUtils.currentUrl();
        const encodedUrl = encodeURIComponent(url);
        history.push(`${LOGIN_PATH}?redirect=${encodedUrl}`);
    }

    static currentParams(): Record<string, string | undefined> {
        return UrlUtils.getParams();
    }

    static currentPathname(): string {
        const path = window.location.hash.substring(1);
        return StringUtils.subBefore(path, '?');
    }

    static currentUrl(): string {
        return window.location.hash.substring(1);
    }

    static currentPathnameLastPart(): string | undefined {
        const path = this.currentPathname();
        return StringUtils.subAfterLast(path, '/') || undefined;
    }

    static open(path: string, label?: string): void {
        if (label) {
            warnDeprecatedPageLabel();
        }
        history.push(path);
    }

    static currentLabel(): string | undefined {
        warnDeprecatedPageLabel();
        return undefined;
    }

    static currentTitle(): string | undefined {
        return getPageTitle();
    }

    static closeCurrent(): void {
        EventBus.emit('closePage', PageUtils.currentUrl());
    }
}
