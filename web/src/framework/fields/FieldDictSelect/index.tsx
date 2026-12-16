import React from "react";
import {Select} from "antd";
import {DictUtils} from "../../utils";
import type {SelectProps} from "antd/es/select";
import type {FieldProps} from '../types';

interface FieldDictSelectProps extends Omit<SelectProps, 'options' | 'children' | 'mode' | 'value' | 'onChange'>, FieldProps<unknown> {
    typeCode: string;
}

export class FieldDictSelect extends React.Component<FieldDictSelectProps> {
    render() {
        const {value, typeCode, onChange, style, ...rest} = this.props;
        const options = DictUtils.dictOptions(typeCode);
        const strValue = value == null ? null : String(value);

        return <Select {...rest}
                       value={strValue}
                       onChange={onChange}
                       style={{width: '100%', ...style}}
                       options={options}
                       notFoundContent={options.length === 0 ? '暂无字典数据' : undefined}
        />;
    }
}
