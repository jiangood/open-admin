export interface DatePickerSpec {
    picker?: 'year' | 'month' | 'quarter';
    showTime?: boolean;
    format?: string;
    time?: boolean;
}

export const DATE_PICKER_SPECS: Record<string, DatePickerSpec> = {
    'YYYY': {picker: 'year'},
    'YYYY-MM': {picker: 'month'},
    'YYYY-QQ': {picker: 'quarter'},
    'YYYY-MM-DD': {},
    'YYYY-MM-DD HH:mm': {showTime: true, format: 'YYYY-MM-DD HH:mm'},
    'YYYY-MM-DD HH:mm:ss': {showTime: true},
    'HH:mm': {time: true, format: 'HH:mm'},
    'HH:mm:ss': {time: true},
}
