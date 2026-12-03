import {UrlUtils} from './UrlUtils';

const PRESET_PREFIX = 'preset:';

const PRESET_PATTERN = /^preset:avatar-(?:[1-9]|1[0-2])$/;

const ZODIAC_LABELS = ['鼠', '牛', '虎', '兔', '龙', '蛇', '马', '羊', '猴', '鸡', '狗', '猪'];

export interface AvatarPreset {
    key: string;
    label: string;
    url: string;
}

export const DEFAULT_AVATAR_URL = '';

function presetUrl(key: string): string | null {
    if (!PRESET_PATTERN.test(key)) {
        return null;
    }
    return UrlUtils.contextPath(`/avatars/${key.substring(PRESET_PREFIX.length)}.svg`);
}

export const FALLBACK_AVATAR_PRESETS: AvatarPreset[] = [
    ...ZODIAC_LABELS.map((label, index) => {
        const key = `${PRESET_PREFIX}avatar-${index + 1}`;
        return {
            key,
            label,
            url: presetUrl(key) as string,
        };
    }),
];

export class AvatarUtils {
    static isPreset(avatar?: string | null): boolean {
        return !!avatar && avatar.startsWith(PRESET_PREFIX);
    }

    static resolve(avatar?: string | null): string {
        if (!avatar) {
            return '';
        }
        if (AvatarUtils.isPreset(avatar)) {
            return presetUrl(avatar) || '';
        }
        return UrlUtils.contextPath(`/file/${avatar}?thumb=1`);
    }
}
