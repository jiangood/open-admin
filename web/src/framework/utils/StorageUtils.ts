export class StorageUtils {
    static get<T>(key: string, defaultValue: T | null = null): T | null {
        const vStr = localStorage.getItem(key);
        if (vStr == null) {
            return defaultValue;
        }

        try {
            return JSON.parse(vStr);
        } catch (error) {
            console.error(`Error parsing storage item for key: ${key}`, error);
            return defaultValue;
        }
    }

    static set<T>(key: string, value: T | null | undefined): void {
        if (value == null) {
            localStorage.removeItem(key);
            return;
        }

        try {
            const dataStr = JSON.stringify(value);
            localStorage.setItem(key, dataStr);
        } catch (error) {
            console.error(`Error stringify storage value for key: ${key}`, error);
        }
    }
}
