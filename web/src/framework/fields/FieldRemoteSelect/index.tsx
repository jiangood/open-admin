import React from 'react';
import {Select} from 'antd';
import {BaseRemoteSelect} from '../BaseRemoteSelect';
import type {SelectProps} from "antd/es/select";
import type {FieldProps} from '../types';

interface FieldRemoteSelectProps extends Omit<SelectProps, 'value' | 'onChange' | 'mode'>, FieldProps<unknown> {
    url: string;
    debounceTime?: number;
    multiple?: boolean;
    paramsProcessor?: (params: Record<string, unknown>) => Record<string, unknown>;
    responseProcessor?: (response: unknown) => unknown;
}

export class FieldRemoteSelect extends BaseRemoteSelect<FieldRemoteSelectProps> {
    static readonly defaultProps = {
        placeholder: '请搜索选择',
    };

    render() {
        const {value, placeholder, multiple, style, ...rest} = this.props;
        const {data, loading} = this.state;

        return (
            <Select
                showSearch={this.getShowSearch()}
                options={data}
                notFoundContent={this.getNotFoundContent()}
                style={{width: '100%', ...style}}
                allowClear
                loading={loading}
                value={value}
                placeholder={placeholder}
                mode={multiple ? 'multiple' : undefined}
                {...rest}
            />
        );
    }
}
