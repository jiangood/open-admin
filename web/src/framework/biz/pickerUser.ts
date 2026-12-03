export interface PickerUser {
    id: string;
    name?: string;
    account?: string;
    phone?: string;
    orgLabel?: string;
    unitLabel?: string;
    [key: string]: unknown;
}

export function formatUserLabel(user: PickerUser): string {
    const extras = [user.account, user.orgLabel || user.unitLabel].filter(Boolean) as string[];
    if (extras.length === 0) {
        return user.name || user.id;
    }
    return `${user.name || ''}（${extras.join(' · ')}）`;
}
