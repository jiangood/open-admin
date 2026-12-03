import {GlobalData} from '../GlobalData';

let currentPageTitle: string | undefined;

function normalize(title?: string): string | undefined {
    return typeof title === 'string' && title.trim() ? title.trim() : undefined;
}

function systemTitle(): string {
    const siteInfo = GlobalData.getSiteInfo();
    // 浏览器标签宽度有限，优先用系统简称，避免挤占页面标题
    return normalize(siteInfo?.shortTitle) || normalize(siteInfo?.title) || 'open-admin';
}

function renderDocumentTitle(): void {
    const next = currentPageTitle ? `${systemTitle()} | ${currentPageTitle}` : systemTitle();
    if (document.title !== next) {
        document.title = next;
    }
}

export function setPageTitle(title?: string): void {
    currentPageTitle = normalize(title);
    renderDocumentTitle();
}

export function refreshDocumentTitle(): void {
    renderDocumentTitle();
}

export function getPageTitle(): string | undefined {
    return currentPageTitle;
}
