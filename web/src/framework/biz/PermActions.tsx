import React from 'react';
import { Button, Dropdown, Popconfirm, Space } from 'antd';
import EllipsisOutlined from '@ant-design/icons/EllipsisOutlined';
import { PermUtils } from '../utils';
import { getModalApi } from '../utils/ModalApi';

export interface PermAction {
    label: React.ReactNode;
    perm?: string;
    onClick?: () => void;
    confirm?: React.ReactNode;
    danger?: boolean;
    disabled?: boolean;
    icon?: React.ReactNode;
    type?: 'primary' | 'dashed' | 'link' | 'text' | 'default';
}

export type ButtonSize = 'small' | 'middle' | 'large';

export interface PermActionsProps {
    more?: boolean;
    visibleCount?: number;
    size?: ButtonSize;
    children?: React.ReactNode;
    actions?: PermAction[];
}

export class PermActions extends React.Component<PermActionsProps> {
    static readonly defaultProps: Partial<PermActionsProps> = {
        more: false,
        visibleCount: 1,
        size: 'middle',
    };

    render() {
        const { children, more, visibleCount = 1, size, actions } = this.props;

        if (actions) {
            return this.renderActions(actions, more, size, visibleCount);
        }

        const checkPerm = (element) => {
            const _props = element?.props;
            return !_props?.perm || PermUtils.hasPermission(_props.perm);
        };

        if (children != null) {
            console.warn(
                '[PermActions] children 写法已不推荐，请改用 actions 数据驱动模式：' +
                '<PermActions actions={[{ label, perm, onClick }]} />'
            );
        }

        const nodes = React.Children.toArray(children).filter(
            (child) => child != null && checkPerm(child)
        );

        if (nodes.length === 0) return null;
        return <Space>{nodes}</Space>;
    }

    private renderButton(action: PermAction, size: 'small' | 'middle' | 'large') {
        const button = (
            <Button
                size={size}
                type={action.type}
                icon={action.icon}
                danger={action.danger}
                disabled={action.disabled}
                onClick={action.confirm ? undefined : action.onClick}
            >
                {action.label}
            </Button>
        );
        if (action.confirm) {
            return (
                <Popconfirm title={action.confirm} onConfirm={action.onClick}>
                    {button}
                </Popconfirm>
            );
        }
        return button;
    }

    private renderActions(
        actions: PermAction[],
        more?: boolean,
        size: 'small' | 'middle' | 'large' = 'small',
        visibleCount: number = 1
    ) {
        const visible = actions.filter((a) => !a.perm || PermUtils.hasPermission(a.perm));
        if (visible.length === 0) return null;

        if (!more || visible.length <= 1) {
            const buttons = visible.map((action, index) => (
                <React.Fragment key={index}>{this.renderButton(action, size)}</React.Fragment>
            ));
            return <Space>{buttons}</Space>;
        }

        const inlineCount = Math.max(1, Math.min(visibleCount, visible.length));
        const inline = visible.slice(0, inlineCount);
        const rest = visible.slice(inlineCount);

        const buttons = inline.map((action, index) => (
            <React.Fragment key={index}>{this.renderButton(action, size)}</React.Fragment>
        ));

        if (rest.length === 0) {
            return <Space>{buttons}</Space>;
        }

        const items = rest.map((action, index) => ({
            key: `more-${index}`,
            label: action.label,
            icon: action.icon,
            danger: action.danger,
            disabled: action.disabled,
            onClick: () => {
                if (action.confirm) {
                    getModalApi().confirm({
                        content: action.confirm,
                        okButtonProps: { danger: action.danger },
                        onOk: () => action.onClick?.(),
                    });
                    return;
                }
                action.onClick?.();
            },
        }));

        return (
            <Space.Compact>
                {buttons}
                <Dropdown menu={{ items }} placement="bottomRight">
                    <Button size={size} icon={<EllipsisOutlined/>}/>
                </Dropdown>
            </Space.Compact>
        );
    }
}
