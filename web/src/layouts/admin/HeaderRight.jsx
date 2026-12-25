import {Avatar, Dropdown, Modal} from "antd";
import BgColorsOutlined from '@ant-design/icons/BgColorsOutlined';
import MoonOutlined from '@ant-design/icons/MoonOutlined';
import SunOutlined from '@ant-design/icons/SunOutlined';
import UserOutlined from '@ant-design/icons/UserOutlined';
import React from "react";
import {HttpClient, PageUtils, GlobalData, history, EventBus, LOGIN_PATH, ThemeSettings, AvatarUtils, getThemeMode, toggleThemeMode} from "../../framework";

export class HeaderRight extends React.Component {

    state = {
        alertVisible: false,
        confirmVisible: false,
        themeSettingsVisible: false,
    };

    unsubscribeLoginInfo = null;
    unsubscribeTheme = null;

    componentDidMount() {
        // 个人中心修改头像/资料后刷新顶栏显示
        this.unsubscribeLoginInfo = EventBus.on('loginInfoChange', () => this.setState({}))
        // 明暗切换后刷新太阳/月亮图标（其它入口切换时也能同步）
        this.unsubscribeTheme = EventBus.on('themeChange', () => this.setState({}))
    }

    componentWillUnmount() {
        if (this.unsubscribeLoginInfo) {
            this.unsubscribeLoginInfo()
        }
        if (this.unsubscribeTheme) {
            this.unsubscribeTheme()
        }
    }

    logout = () => {
        HttpClient.post('auth/logout', null, null, {autoShowErrorMessage: false}).then(() => {
            localStorage.clear()
            this.setState({alertVisible: true})
        }).catch(e => {
            console.error('[HeaderRight] 退出登录失败:', e);
            this.setState({confirmVisible: true})
        })
    }

    account = () => {
        PageUtils.open('/user-center')
    }

    renderThemeModeToggle = () => {
        const isDark = getThemeMode() === 'dark';
        const title = isDark ? '切换到浅色模式' : '切换到深色模式';
        return (
            <button type="button" className='item' title={title} aria-label={title}
                    onClick={() => toggleThemeMode()}>
                {isDark ? <SunOutlined/> : <MoonOutlined/>}
            </button>
        )
    }

    renderThemeSettings = () => {
        return (
            <button type="button" className='item' title="界面设置" aria-label="界面设置"
                    onClick={() => this.setState({themeSettingsVisible: true})}>
                <BgColorsOutlined/>
            </button>
        )
    }

    renderThemeSettingsDrawer = () => {
        return (
            <ThemeSettings open={this.state.themeSettingsVisible}
                           onClose={() => this.setState({themeSettingsVisible: false})}/>
        )
    }

    render() {
        const info = GlobalData.getLoginInfo()
        const avatarSrc = AvatarUtils.resolve(info.avatar)
        const rawVersion = String(GlobalData.getSiteInfo()?.version || '').trim()
        const version = rawVersion
            ? (/^v/i.test(rawVersion) ? rawVersion : `v${rawVersion}`)
            : ''

        const menuItems = [
            {key: 'user-center', label: '个人中心'},
            {key: 'logout', label: '退出登录'},
        ]

        const renderPopup = (menu) => (
            <div className='account-dropdown-panel'>
                <div className='account-dropdown-profile'>
                    <div className='account-dropdown-name' title={info.name || ''}>{info.name || '-'}</div>
                    {info.account && (
                        <div className='account-dropdown-account' title={`@${info.account}`}>@{info.account}</div>
                    )}
                </div>
                {menu}
                {version && <div className='account-dropdown-footer'>{version}</div>}
            </div>
        )

        return <div className='header-right'>
            {this.renderThemeModeToggle()}

            {this.renderThemeSettings()}

            <Dropdown
                classNames={{root: 'account-dropdown'}}
                popupRender={renderPopup}
                menu={{
                    onClick: ({key}) => {
                        if (key === 'user-center') {
                            this.account()
                        } else if (key === 'logout') {
                            this.logout();
                        }
                    },
                    items: menuItems,
                }}
            >
                <div className='item' style={{cursor: 'pointer'}}>
                    <Avatar size="default" src={avatarSrc || undefined} icon={<UserOutlined/>}/>
                    <span className='pc-only' style={{marginLeft: 8}}>{info.name}</span>
                </div>
            </Dropdown>

            <Modal open={this.state.alertVisible} title="提示" okText="确定"
                   onCancel={() => this.setState({alertVisible: false})}
                   onOk={() => {
                       this.setState({alertVisible: false});
                        EventBus.emit('logoutSuccess');
                        history.replace(LOGIN_PATH)
                    }}>
                 退出登录成功
            </Modal>
            <Modal open={this.state.confirmVisible} title="确认操作" okText="确定" cancelText="取消"
                   onCancel={() => this.setState({confirmVisible: false})}
                   onOk={() => {
                       this.setState({confirmVisible: false});
                       localStorage.clear();
                       EventBus.emit('logoutSuccess');
                       history.replace(LOGIN_PATH)
                   }}>
                退出登录失败，是否清空缓存
            </Modal>

            {this.renderThemeSettingsDrawer()}
        </div>
    }
}
