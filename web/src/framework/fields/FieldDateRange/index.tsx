import React from "react";
import dayjs from "dayjs";
import {DatePicker, TimePicker} from "antd";
import {DateUtils, StringUtils} from "../../utils";
import {DATE_PICKER_SPECS} from '../datePickerSpecs';
import type {FieldProps} from '../types';

const SP = StringUtils.ISO_SPLITTER;

export type FieldDateRangeValue = string;

export interface FieldDateRangeProps extends FieldProps<FieldDateRangeValue> {
    type?: string;
    placeholder?: string | [string, string];
    disabled?: boolean | [boolean, boolean];
    style?: React.CSSProperties;
    [key: string]: unknown;
}

export class FieldDateRange extends React.Component<FieldDateRangeProps> {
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

        const Picker = spec.time ? TimePicker.RangePicker : DatePicker.RangePicker;
        return <Picker
            value={this.strToDate(value)}
            onChange={v => onChange?.(this.dateToStr(v, formattedType))}
            {...spec}
            {...rest}
        />;
    }

    strToDate(v: string | null | undefined): [dayjs.Dayjs, dayjs.Dayjs] | null {
        if (!v) {
            return null;
        }

        const arr = v.split(SP);
        const s1 = arr[0];
        const s2 = arr[1];
        return [dayjs(s1), dayjs(s2)];
    }

    dateToStr(dateArr: [dayjs.Dayjs | null, dayjs.Dayjs | null] | null, fmt: string): string {
        if (dateArr == null) {
            return "";
        }

        const arr = dateArr as [dayjs.Dayjs | null, dayjs.Dayjs | null];
        const d1 = arr[0];
        const d2 = arr[1];

        const s1 = d1 ? d1.format(fmt) : "";
        const s2 = d2 ? d2.format(fmt) : "";

        return s1 + SP + s2;
    }
}
