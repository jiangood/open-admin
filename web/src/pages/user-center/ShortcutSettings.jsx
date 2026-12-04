import React from "react";
import {Button, Empty, Spin, Tree} from "antd";
import DeleteOutlined from '@ant-design/icons/DeleteOutlined';
import HolderOutlined from '@ant-design/icons/HolderOutlined';
import SaveOutlined from '@ant-design/icons/SaveOutlined';
import {EventBus, getMessageApi, HttpClient, NamedIcon} from "../../framework";
import "./ShortcutSettings.less";

const MAX_SHORTCUTS = 10;

/**
 * 个人中心「快捷菜单」Tab。
 * <p>
 * 直接在 Tab 内展示菜单树与已选列表，支持多选、拖拽排序后保存。
 */
export default class ShortcutSettings extends React.Component {

    state = {
        shortcuts: [],
        loading: false,
        dirty: false,
        options: [],
        optionsLoading: false,
        selected: [],
        saving: false,
        dragIndex: -1,
    };

    componentDidMount() {
        this.loadShortcuts();
        this.loadOptions();
    }

    loadShortcuts = () => {
        this.setState({loading: true});
        return HttpClient.get('admin/user-center/shortcuts', null, {autoShowErrorMessage: false})
            .then(rs => {
                const shortcuts = rs.data || [];
                this.setState({shortcuts, selected: shortcuts.map(item => ({...item}))});
            })
            .catch(() => this.setState({shortcuts: [], selected: []}))
            .finally(() => this.setState({loading: false}));
    };

    loadOptions = () => {
        this.setState({optionsLoading: true});
        return HttpClient.get('admin/user-center/shortcut-options', null)
            .then(rs => this.setState({options: rs.data || []}))
            .finally(() => this.setState({optionsLoading: false}));
    };

    flattenOptions = () => {
        const map = new Map();
        const walk = (nodes) => {
            (nodes || []).forEach(node => {
                map.set(node.key, node);
                walk(node.children);
            });
        };
        walk(this.state.options);
        return map;
    };

    onCheck = (checkedKeys) => {
        const keys = Array.isArray(checkedKeys) ? checkedKeys : (checkedKeys?.checked || []);
        const optionMap = this.flattenOptions();
        const pageKeys = keys.filter(key => optionMap.get(key)?.isLeaf);

        if (pageKeys.length > MAX_SHORTCUTS) {
            getMessageApi().warning(`快捷菜单最多选择 ${MAX_SHORTCUTS} 个`);
            return;
        }

        const selected = this.state.selected;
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
        this.applySelected(next);
    };

    /** 与已保存配置对比，决定「保存」是否可用 */
    applySelected = (selected) => {
        const {shortcuts} = this.state;
        const dirty = selected.length !== shortcuts.length
            || selected.some((item, index) => item.id !== shortcuts[index].id);
        this.setState({selected, dirty});
    };

    removeSelected = (id) => {
        this.applySelected(this.state.selected.filter(item => item.id !== id));
    };

    onDragStart = (dragIndex) => {
        this.setState({dragIndex});
    };

    onDragOver = (event) => {
        // 必须阻止默认行为，否则浏览器不会触发 drop
        event.preventDefault();
    };

    onDrop = (dropIndex) => {
        const {dragIndex, selected} = this.state;
        if (dragIndex < 0 || dragIndex === dropIndex) {
            this.setState({dragIndex: -1});
            return;
        }
        const next = [...selected];
        const [moved] = next.splice(dragIndex, 1);
        next.splice(dropIndex, 0, moved);
        this.setState({dragIndex: -1});
        this.applySelected(next);
    };

    save = () => {
        const menuIds = this.state.selected.map(item => item.id);
        this.setState({saving: true});
        HttpClient.post('admin/user-center/shortcuts', {menuIds})
            .then(rs => {
                const shortcuts = rs.data || [];
                this.setState({
                    shortcuts,
                    selected: shortcuts.map(item => ({...item})),
                    dirty: false,
                });
                EventBus.emit('shortcutsChange');
                getMessageApi().success(rs?.message || '保存成功');
            })
            .finally(() => {
                this.setState({saving: false});
            });
    };

    buildTreeData = (nodes) => (nodes || []).map(node => ({
        key: node.key,
        title: node.title,
        icon: node.icon ? <NamedIcon name={node.icon}/> : undefined,
        disableCheckbox: node.disableCheckbox,
        selectable: node.selectable !== false,
        isLeaf: node.isLeaf,
        children: node.children ? this.buildTreeData(node.children) : undefined,
    }));

    renderSelectedItem = (item, index) => {
        const {dragIndex} = this.state;
        return <div
            key={item.id}
            className={'shortcut-selected-item' + (dragIndex === index ? ' dragging' : '')}
            draggable
            onDragStart={(event) => {
                event.dataTransfer.effectAllowed = 'move';
                this.onDragStart(index);
            }}
            onDragOver={this.onDragOver}
            onDrop={(event) => {
                event.preventDefault();
                this.onDrop(index);
            }}
            onDragEnd={() => this.setState({dragIndex: -1})}
        >
            <HolderOutlined className='shortcut-drag-handle'/>
            {item.icon && <NamedIcon name={item.icon} className='shortcut-item-icon'/>}
            <span className='shortcut-item-name' title={item.name}>{item.name}</span>
            <Button type="text" size="small" danger
                    aria-label={`移除 ${item.name}`}
                    icon={<DeleteOutlined/>}
                    onClick={() => this.removeSelected(item.id)}/>
        </div>;
    };

    render() {
        const {
            loading,
            dirty,
            options,
            optionsLoading,
            selected,
            saving,
        } = this.state;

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
                            onClick={this.save}>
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
                                    treeData={this.buildTreeData(options)}
                                    checkedKeys={{
                                        checked: selected.map(item => item.id),
                                        halfChecked: [],
                                    }}
                                    onCheck={this.onCheck}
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
                            : selected.map(this.renderSelectedItem)}
                    </div>
                </div>
            </div>
        </div>;
    }
}
