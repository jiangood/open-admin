export function orgTreeUrl(type: string): string {
    return type === 'dept' ? '/sys-org/dept-tree' : '/sys-org/unit-tree';
}
