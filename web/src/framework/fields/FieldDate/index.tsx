import React from "react";
import dayjs from "dayjs";
import {DatePicker, TimePicker} from "antd";
import {DateUtils} from "../../utils";
import {DATE_PICKER_SPECS} from '../datePickerSpecs';
import type {FieldProps} from '../types';

export interface FieldDateProps extends FieldProps<string> {
    type?: string;
    placeholder?: string;
    disabled?: boolean;
    style?: React.CSSProperties;
    [key: string]: unknown;
}

export class FieldDate extends React.Component<FieldDateProps> {
    static readonly defaultProps = {
        type: 'YYYY-MM-DD'
    };

    render() {
        const {type, value, onChange, ...rest} = this.props;
        const formattedType = DateUtils.convertTypeToFormat(type as string);
        const spec = DATE_PICKER_SPECS[formattedType];

        if (!spec) {
            return <div>未知组件 {formattedType}</div>;
        }

        const Picker = spec.time ? TimePicker : DatePicker;
        return <Picker
            value={this.strToDate(value, formattedType)}
            onChange={v => onChange?.(this.dateToStr(v, formattedType))}
            {...spec}
            {...rest}
        />;
    }

    strToDate(value: string | number | dayjs.Dayjs | null | undefined, fmt: string): dayjs.Dayjs | null | undefined {
        if (value != null && value !== '') {
            const type = typeof value;
            if (type === 'string' || type === 'number') {
                return dayjs(value as string | number, fmt);
            }
        }

        return value as dayjs.Dayjs | null | undefined;
    }

    dateToStr(date: dayjs.Dayjs | null | undefined, fmt: string): string {
        return date ? date.format(fmt) : (null as unknown as string);
    }
}
