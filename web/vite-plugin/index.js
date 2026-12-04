import fs from 'node:fs';
import path from 'node:path';

const VIRTUAL_ID = 'virtual:open-admin/routes';
const RESOLVED_ID = '\0open-admin:routes';

function walk(dir, out = []) {
    if (!fs.existsSync(dir)) return out;
    for (const item of fs.readdirSync(dir)) {
        const full = path.join(dir, item);
        if (fs.statSync(full).isDirectory()) {
            walk(full, out);
        } else {
            out.push(full.split(path.sep).join('/'));
        }
    }
    return out;
}

const PAGE_EXT_RE = /\.(jsx|tsx)$/;
const PAGE_PATH_RE = /src\/pages\/(.+)\.(jsx|tsx)$/;

function collectPageFiles(root) {
    const business = walk(path.resolve(root, 'src/pages')).filter(f => PAGE_EXT_RE.test(f));
    const framework = [];
    const scopeDir = path.resolve(root, 'node_modules/@jiangood');
    if (fs.existsSync(scopeDir)) {
        for (const pkg of fs.readdirSync(scopeDir)) {
            framework.push(...walk(path.join(scopeDir, pkg, 'src/pages')).filter(f => PAGE_PATH_RE.test(f)));
        }
    }
    return [...business, ...framework];
}

function fileToRoutePath(file) {
    const m = file.match(PAGE_PATH_RE);
    if (!m) return null;
    const mainName = m[1].split('/').pop();
    if (mainName.charAt(0) !== mainName.charAt(0).toLowerCase()) return null;
    let routePath = '/' + m[1].replaceAll('$', ':');
    if (routePath.endsWith('/index')) routePath = routePath.substring(0, routePath.length - 6);
    return routePath || '/';
}

function defaultPageMeta(relPath) {
    // /login 是框架约定的登录页路径：业务项目覆盖该页面时无需再声明 pageMeta
    if (relPath === 'login' || relPath === 'login/index') return {requiresAuth: false, layout: 'blank'};
    return {requiresAuth: true, layout: 'admin'};
}

const pageMetaCache = new Map();

/** 提取 pageMeta 的对象字面量源码（保留换行与注释，供路由表内联使用） */
function readPageMetaSource(file) {
    try {
        const source = fs.readFileSync(file, 'utf8');
        const matched = source.match(/export\s+const\s+pageMeta(?:\s*:\s*[^=]+)?\s*=\s*\{/);
        if (!matched) return '';
        const start = matched.index + matched[0].length - 1;
        let depth = 0;
        for (let i = start; i < source.length; i++) {
            const ch = source[i];
            if (ch === '{') depth++;
            else if (ch === '}') {
                depth--;
                if (depth === 0) return source.substring(start, i + 1);
            }
        }
        return '';
    } catch {
        return '';
    }
}

const PAGE_META_HELPER = `function __resolvePageMeta(mod, defaults) {
    let meta = mod?.pageMeta;
    if (meta != null && typeof meta !== 'object') {
        console.warn('[open-admin] 页面 pageMeta 必须是对象，已忽略');
        meta = null;
    }
    const requiresAuth = typeof meta?.requiresAuth === 'boolean' ? meta.requiresAuth : defaults.requiresAuth;
    let layout = meta?.layout === 'admin' || meta?.layout === 'blank' ? meta.layout : defaults.layout;
    if (!requiresAuth && layout === 'admin') {
        console.warn('[open-admin] pageMeta：requiresAuth=false 时必须使用 blank 布局，已自动修正');
        layout = 'blank';
    }
    const title = typeof meta?.title === 'string' && meta.title.trim() ? meta.title.trim() : undefined;
    return {requiresAuth, layout, title};
}`;

function toImportPath(root, file) {
    const nm = file.indexOf('/node_modules/');
    if (nm !== -1) {
        // 依赖框架包：bare specifier，如 @jiangood/open-admin/src/pages/login.jsx
        return file.substring(nm + '/node_modules/'.length);
    }
    // 项目内页面：root 相对，如 /src/pages/login.jsx
    return '/' + path.relative(root, file).split(path.sep).join('/');
}

function generateRoutesModule(root) {
    const seen = new Set();
    const imports = [`import React from 'react';`];
    const entries = [];
    collectPageFiles(root).forEach((file, i) => {
        const pageMatch = file.match(PAGE_PATH_RE);
        const routePath = fileToRoutePath(file);
        if (!routePath || !pageMatch) return;
        const metaSource = readPageMetaSource(file);
        pageMetaCache.set(file, metaSource);
        if (seen.has(routePath)) {
            console.warn(`[open-admin] 路由 ${routePath} 被覆盖（来自 ${file}）`);
            return;
        }
        seen.add(routePath);
        const defaults = defaultPageMeta(pageMatch[1]);
        // 页面按需加载：只把 pageMeta 内联进路由表，避免首屏打包全部页面
        imports.push(`const P${i} = React.lazy(() => import(${JSON.stringify(toImportPath(root, file))}));`);
        entries.push(`    {path: ${JSON.stringify(routePath)}, component: P${i}, meta: __resolvePageMeta({pageMeta: ${metaSource || '{}'}}, ${JSON.stringify(defaults)})},`);
    });
    return `${imports.join('\n')}\n\n${PAGE_META_HELPER}\n\nexport default [\n${entries.join('\n')}\n];\n`;
}

export default function openAdmin() {
    let root;
    return {
        name: 'open-admin',

        configResolved(resolved) {
            root = resolved.root;
        },

        resolveId(id) {
            if (id === VIRTUAL_ID) return RESOLVED_ID;
        },

        load(id) {
            if (id === RESOLVED_ID) return generateRoutesModule(root);
        },

        configureServer(server) {
            const reloadRoutes = () => {
                const mod = server.moduleGraph.getModuleById(RESOLVED_ID);
                if (mod) {
                    server.moduleGraph.invalidateModule(mod);
                    server.ws.send({type: 'full-reload'});
                }
            };
            const onPagesFileChange = (file) => {
                const normalized = file.split(path.sep).join('/');
                if (!PAGE_PATH_RE.test(normalized)) return;
                reloadRoutes();
            };
            // 只有 pageMeta 变化才重建路由表；普通页面代码交由 React Fast Refresh 处理
            const onPageFileChange = (file) => {
                const normalized = file.split(path.sep).join('/');
                if (!PAGE_PATH_RE.test(normalized)) return;
                const next = readPageMetaSource(normalized);
                if (pageMetaCache.get(normalized) === next) return;
                pageMetaCache.set(normalized, next);
                reloadRoutes();
            };
            server.watcher.on('add', onPagesFileChange);
            server.watcher.on('unlink', onPagesFileChange);
            server.watcher.on('change', onPageFileChange);
        },
    };
}
