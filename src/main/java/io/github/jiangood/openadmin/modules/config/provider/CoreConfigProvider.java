package io.github.jiangood.openadmin.modules.config.provider;

import io.github.jiangood.openadmin.framework.config.dynamic.ConfigGroup;
import io.github.jiangood.openadmin.framework.config.dynamic.Configs;
import io.github.jiangood.openadmin.framework.spi.ConfigProvider;
import io.github.jiangood.openadmin.modules.config.CoreConfigKeys;
import io.github.jiangood.openadmin.util.dto.Option;
import org.springframework.stereotype.Component;

import java.util.List;

@Component
public class CoreConfigProvider implements ConfigProvider {
    private static final List<Option> MENU_MODE_OPTIONS = List.of(
            new Option("top", "全顶部菜单"),
            new Option("top_side", "顶部+侧边菜单"),
            new Option("side", "全侧边菜单")
    );

    private static final List<Option> THEME_PRESET_OPTIONS = List.of(
            new Option("antd", "Ant Design 默认"),
            new Option("graphite", "石墨灰"),
            new Option("indigo", "靛蓝"),
            new Option("purple", "紫罗兰"),
            new Option("pink", "樱花粉"),
            new Option("red", "中国红"),
            new Option("orange", "暖橙"),
            new Option("green", "翠竹"),
            new Option("cyan", "青碧")
    );

    @Override
    public List<ConfigGroup> define() {
        return List.of(
                Configs.group("site", "站点信息", 10)
                        .description("登录页与后台框架展示信息，保存后立即生效")
                        .add(Configs.string(CoreConfigKeys.TITLE, "系统标题")
                                .defaultValue("管理系统")
                                .asRequired()
                                .asPublic()
                                .hint("登录页与侧栏显示的系统名称"))
                        .add(Configs.string(CoreConfigKeys.SHORT_TITLE, "系统简称")
                                .asPublic()
                                .hint("侧栏、浏览器标题等空间受限处显示；留空则使用系统标题"))
                        .add(Configs.bool(CoreConfigKeys.WATER_MARK, "显示水印")
                                .defaultValue(false)
                                .asPublic()
                                .hint("登录后页面右下角显示当前用户水印"))
                        .add(Configs.string(CoreConfigKeys.LOGIN_BOX_BOTTOM_TIP, "登录框底部提示")
                                .asPublic()
                                .hint("显示在登录框底部，可留空"))
                        .add(Configs.string(CoreConfigKeys.LOGIN_FOOTER, "登录页底部信息")
                                .asPublic()
                                .hint("显示在登录页最底部，可填写技术支持、版权信息等；末尾自动显示系统版本号，留空则仅显示版本号")),
                Configs.group("ui", "默认界面", 15)
                        .description("未自定义用户的默认主题色、页签模式与菜单模式")
                        .add(Configs.select(CoreConfigKeys.UI_THEME_PRESET, "主题色", THEME_PRESET_OPTIONS)
                                .defaultValue("antd")
                                .asPublic()
                                .hint("对应顶栏「界面设置」中的主题色预设；用户自行修改后以个人设置为准"))
                        .add(Configs.bool(CoreConfigKeys.UI_TABS_ENABLED, "页签模式")
                                .defaultValue(true)
                                .asPublic()
                                .hint("开启后保留已打开的页签；关闭则为单页模式；用户可在顶栏自行切换"))
                        .add(Configs.select(CoreConfigKeys.UI_MENU_MODE, "菜单模式", MENU_MODE_OPTIONS)
                                .defaultValue("top_side")
                                .asPublic()
                                .hint("全顶部菜单将全部层级放在顶栏下拉展开，不显示侧边栏；顶部+侧边菜单只在顶栏显示一级目录，子菜单在左侧；全侧边菜单将完整菜单树放在左侧；移动端固定使用抽屉导航"))
        );
    }
}
