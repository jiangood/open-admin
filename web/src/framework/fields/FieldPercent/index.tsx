import {InputNumber, Space} from 'antd';
import type {InputNumberProps} from 'antd';
import React from 'react';
import type {FieldProps} from '../types';

export interface FieldPercentProps extends Omit<InputNumberProps, 'value' | 'onChange'>, FieldProps<number> {
    precision?: number;
}

export class FieldPercent extends React.Component<FieldPercentProps> {
    static readonly defaultProps = {
        precision: 2,
    };

    render() {
        const {value, onChange, precision, ...rest} = this.props;

        return (
            <Space.Compact>
                <InputNumber
                    min={0}
                    max={100}
                    value={value != null ? Number((value * 100).toFixed(precision)) : null}
                    onChange={v => {
                        if (v != null) {
                            const percentValue = Number((v / 100).toFixed(precision));
                            onChange?.(percentValue);
                        }
                    }}
                    {...rest}
                />
                <Space.Addon>%</Space.Addon>
            </Space.Compact>

        );
    }
}
