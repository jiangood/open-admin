import React from "react";
import {App, Button, Empty, Spin, Tree} from "antd";
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import HolderOutlined from '@ant-design/icons/HolderOutlined';
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import {EventBus, HttpClient, NamedIcon} from "../../framework";
import "./ShortcutSettings.less";

const MAX_SHORTCUTS = 10;

/**
 * 个人中心「快捷菜单」Tab。
 * <p>
 * 直接在 Tab 内展示菜单树与已选列表，支持多选、拖拽排序后保存。
 */
export default function ShortcutSettings() {
    const {message} = App.useApp();
    const [state, setState] = React.useState({
        shortcuts: [],
        loading: false,
        dirty: false,
        options: [],
        optionsLoading: false,
        selected: [],
        saving: false,
        dragIndex: -1,
    });
    const {
        shortcuts,
        loading,
        dirty,
        options,
        optionsLoading,
        selected,
        saving,
        dragIndex,
    } = state;

    const patchState = patch => setState(prev => ({...prev, ...patch}));

    const loadShortcuts = React.useCallback(() => {
        setState(prev => ({...prev, loading: true}));
        return HttpClient.get('user-center/shortcuts', null, {autoShowErrorMessage: false})
            .then(rs => {
                const shortcuts = rs.data || [];
                setState(prev => ({
                    ...prev,
                    shortcuts,
                    selected: shortcuts.map(item => ({...item})),
                }));
            })
            .catch(() => setState(prev => ({...prev, shortcuts: [], selected: []})))
            .finally(() => setState(prev => ({...prev, loading: false})));
    }, []);

    const loadOptions = React.useCallback(() => {
        setState(prev => ({...prev, optionsLoading: true}));
        return HttpClient.get('user-center/shortcut-options', null)
            .then(rs => setState(prev => ({...prev, options: rs.data || []})))
            .finally(() => setState(prev => ({...prev, optionsLoading: false})));
    }, []);

    React.useEffect(() => {
        loadShortcuts();
        loadOptions();
    }, [loadShortcuts, loadOptions]);

    const flattenOptions = () => {
        const map = new Map();
        const walk = (nodes) => {
            (nodes || []).forEach(node => {
                map.set(node.key, node);
                walk(node.children);
            });
        };
        walk(options);
        return map;
    };

    const applySelected = (nextSelected) => {
        const nextDirty = nextSelected.length !== shortcuts.length
            || nextSelected.some((item, index) => item.id !== shortcuts[index].id);
        setState(prev => ({...prev, selected: nextSelected, dirty: nextDirty}));
    };

    const onCheck = (checkedKeys) => {
        const keys = Array.isArray(checkedKeys) ? checkedKeys : (checkedKeys?.checked || []);
        const optionMap = flattenOptions();
        const pageKeys = keys.filter(key => optionMap.get(key)?.isLeaf);

        if (pageKeys.length > MAX_SHORTCUTS) {
            message.warning(`快捷菜单最多选择 ${MAX_SHORTCUTS} 个`);
            return;
        }

        const selectedIds = new Set(selected.map(item => item.id));
        const next = selected.filter(item => pageKeys.includes(item.id));
        pageKeys.forEach(key => {
            if (!selectedIds.has(key)) {
                const node = optionMap.get(key);
                next.push({
                    id: node.key,
                    name: node.title,
                    path: node.path,
                    icon: node.icon,
                });
            }
        });
        applySelected(next);
    };

    const removeSelected = (id) => {
        applySelected(selected.filter(item => item.id !== id));
    };

    const onDragStart = (index) => {
        patchState({dragIndex: index});
    };

    const onDragOver = (event) => {
        // 必须阻止默认行为，否则浏览器不会触发 drop
        event.preventDefault();
    };

    const onDrop = (dropIndex) => {
        if (dragIndex < 0 || dragIndex === dropIndex) {
            patchState({dragIndex: -1});
            return;
        }
        const next = [...selected];
        const [moved] = next.splice(dragIndex, 1);
        next.splice(dropIndex, 0, moved);
        patchState({dragIndex: -1});
        applySelected(next);
    };

    const save = () => {
        const menuIds = selected.map(item => item.id);
        patchState({saving: true});
        HttpClient.post('user-center/shortcuts', {menuIds})
            .then(rs => {
                const nextShortcuts = rs.data || [];
                setState(prev => ({
                    ...prev,
                    shortcuts: nextShortcuts,
                    selected: nextShortcuts.map(item => ({...item})),
                    dirty: false,
                }));
                EventBus.emit('shortcutsChange');
                message.success(rs?.message || '保存成功');
            })
            .finally(() => {
                patchState({saving: false});
            });
    };

    const buildTreeData = (nodes) => (nodes || []).map(node => ({
        key: node.key,
        title: node.title,
        icon: node.icon ? <NamedIcon name={node.icon}/> : undefined,
        disableCheckbox: node.disableCheckbox,
        selectable: node.selectable !== false,
        isLeaf: node.isLeaf,
        children: node.children ? buildTreeData(node.children) : undefined,
    }));

    const renderSelectedItem = (item, index) => (
        <div
            key={item.id}
            className={'shortcut-selected-item' + (dragIndex === index ? ' dragging' : '')}
            draggable
            onDragStart={(event) => {
                event.dataTransfer.effectAllowed = 'move';
                onDragStart(index);
            }}
            onDragOver={onDragOver}
            onDrop={(event) => {
                event.preventDefault();
                onDrop(index);
            }}
            onDragEnd={() => patchState({dragIndex: -1})}
        >
            <HolderOutlined className='shortcut-drag-handle'/>
            {item.icon && <NamedIcon name={item.icon} className='shortcut-item-icon'/>}
            <span className='shortcut-item-name' title={item.name}>{item.name}</span>
            <Button type="text" size="small" danger
                    aria-label={`移除 ${item.name}`}
                    icon={<DeleteOutlined/>}
                    onClick={() => removeSelected(item.id)}/>
        </div>
    );

    return <div className='shortcut-tab'>
        <div className='shortcut-tab-head'>
            <span className='shortcut-tab-tip'>
                勾选要固定在左侧菜单顶部的页面，最多 {MAX_SHORTCUTS} 个；拖动右侧条目可调整顺序。
            </span>
            <div className='shortcut-tab-actions'>
                {dirty && <span className='shortcut-tab-dirty'>有未保存的修改</span>}
                <Button type="primary"
                        icon={<SaveOutlined/>}
                        loading={saving}
                        disabled={!dirty || loading}
                        onClick={save}>
                    保存
                </Button>
            </div>
        </div>

        <div className='shortcut-config'>
            <div className='shortcut-config-pane'>
                <div className='shortcut-config-title'>选择菜单</div>
                <div className='shortcut-tree-box'>
                    {optionsLoading
                        ? <div className='shortcut-loading'><Spin size='small'/></div>
                        : options.length === 0
                            ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE}
                                     description='当前没有可配置的页面菜单'/>
                            : <Tree
                                key={options.length}
                                checkable
                                checkStrictly
                                showIcon
                                defaultExpandAll
                                disabled={loading}
                                treeData={buildTreeData(options)}
                                checkedKeys={{
                                    checked: selected.map(item => item.id),
                                    halfChecked: [],
                                }}
                                onCheck={onCheck}
                            />}
                </div>
            </div>

            <div className='shortcut-config-pane'>
                <div className='shortcut-config-title'>
                    已选 {selected.length}/{MAX_SHORTCUTS}
                </div>
                <div className='shortcut-selected-box'>
                    {selected.length === 0
                        ? <Empty image={Empty.PRESENTED_IMAGE_SIMPLE}
                                 description='从左侧勾选页面菜单'/>
                        : selected.map(renderSelectedItem)}
                </div>
            </div>
        </div>
    </div>;
}
