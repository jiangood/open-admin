import fs from 'node:fs';
import path from 'node:path';

const VIRTUAL_ID = 'virtual:open-admin/routes';
const RESOLVED_ID = '\0open-admin:routes';

/**
 * 默认稳定分块：React / antd 在两次发版之间通常不变，单独成 chunk 后业务代码改动不会让整包换哈希。
 * 不能把 @ant-design/icons 并进 antd：NamedIcon 通过 import.meta.glob 按需加载全部图标，合并会让首屏多加载约 1MB。
 * 也不要按 /node_modules/ 兜底拆 vendor：epubjs、marked、tinymce 等页面级依赖会被提前到首屏。
 */
const DEFAULT_CHUNK_GROUPS = [
    {name: 'react', test: /[\\/]node_modules[\\/](react|react-dom|scheduler)[\\/]/, priority: 30},
    {name: 'antd', test: /[\\/]node_modules[\\/](antd|@ant-design[\\/](?!icons)|rc-[^\\/]+|@rc-component)[\\/]/, priority: 20},
];

/** 项目已自行配置分块时不再注入默认值 */
function hasOwnChunking(config) {
    const output = config?.build?.rolldownOptions?.output ?? config?.build?.rollupOptions?.output;
    if (!output) return false;
    const outputs = Array.isArray(output) ? output : [output];
    return outputs.some(item => item && (item.codeSplitting !== undefined || item.advancedChunks !== undefined || item.manualChunks !== undefined));
}

/** 部署后旧标签页懒加载的 chunk 已被删除时自动刷新；10 秒窗口避免死循环 */
const PRELOAD_ERROR_SCRIPT = `(function () {
    var KEY = 'oa:preload-reload-at';
    var reload = function () {
        var last = 0;
        try {
            last = Number(sessionStorage.getItem(KEY) || 0);
        } catch (e) {
            return;
        }
        if (Date.now() - last < 10000) return;
        try {
            sessionStorage.setItem(KEY, String(Date.now()));
        } catch (e) {
            return;
        }
        location.reload();
    };
    window.addEventListener('vite:preloadError', reload);
})();`;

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

const PAGE_META_DECL_RE = /export\s+const\s+pageMeta(?:\s*:\s*[^=]+)?\s*=\s*\{/;
/** 这些字符/关键字之后出现的 `/` 按正则字面量处理，其余按除号处理 */
const REGEX_PRECEDING_CHARS = new Set(['', '=', '(', ',', ':', '[', '!', '&', '|', '?', '{', '}', ';', '+', '-', '*', '%', '<', '>', '~', '^']);
const REGEX_PRECEDING_WORDS = new Set(['return', 'case', 'typeof', 'instanceof', 'in', 'of', 'new', 'delete', 'void', 'yield', 'await', 'do', 'else', 'throw']);
const IDENTIFIER_CHAR_RE = /[A-Za-z0-9_$]/;

function skipQuoted(source, index) {
    const quote = source[index];
    let i = index + 1;
    while (i < source.length) {
        const ch = source[i];
        if (ch === '\\') {
            i += 2;
            continue;
        }
        if (ch === quote) return i + 1;
        i++;
    }
    return -1;
}

function skipRegex(source, index) {
    let i = index + 1;
    let inClass = false;
    while (i < source.length) {
        const ch = source[i];
        if (ch === '\\') {
            i += 2;
            continue;
        }
        if (ch === '\n') return -1;
        if (ch === '[') inClass = true;
        else if (ch === ']') inClass = false;
        else if (ch === '/' && !inClass) {
            i++;
            while (i < source.length && /[a-z]/i.test(source[i])) i++;
            return i;
        }
        i++;
    }
    return -1;
}

/**
 * 从对象字面量的 `{` 开始截取完整源码，跳过字符串、模板字符串、正则与注释，
 * 避免其中的花括号干扰配对。
 */
function extractObjectLiteral(source, start) {
    let i = start;
    let depth = 0;
    // last 为上一个有效字符，word/lastWord 用于区分正则字面量与除号（如 return /re/ 与 a / b）
    let last = '';
    let word = '';
    let lastWord = '';
    // 模板字符串与 `${...}` 表达式可互相嵌套，分别记录当前所处的模板层与表达式起始深度
    const templates = [];
    const expressions = [];

    const finishWord = () => {
        if (word) {
            lastWord = word;
            word = '';
        }
    };
    const resetValue = () => {
        word = '';
        lastWord = '';
        last = 'x';
    };

    while (i < source.length) {
        const ch = source[i];
        if (templates.length) {
            if (ch === '\\') {
                i += 2;
                continue;
            }
            if (ch === '`') {
                templates.pop();
                resetValue();
                i++;
                continue;
            }
            if (ch === '$' && source[i + 1] === '{') {
                expressions.push(depth + 1);
                depth++;
                templates.pop();
                resetValue();
                last = '';
                i += 2;
                continue;
            }
            i++;
            continue;
        }
        const next = source[i + 1];
        if (ch === '/' && next === '/') {
            const nl = source.indexOf('\n', i + 2);
            i = nl === -1 ? source.length : nl + 1;
            continue;
        }
        if (ch === '/' && next === '*') {
            const end = source.indexOf('*/', i + 2);
            if (end === -1) return '';
            i = end + 2;
            continue;
        }
        if (ch === '"' || ch === "'") {
            const end = skipQuoted(source, i);
            if (end === -1) return '';
            i = end;
            resetValue();
            continue;
        }
        if (ch === '`') {
            templates.push(true);
            word = '';
            lastWord = '';
            i++;
            continue;
        }
        if (ch === '/' && (REGEX_PRECEDING_CHARS.has(last) || REGEX_PRECEDING_WORDS.has(word || lastWord))) {
            const end = skipRegex(source, i);
            if (end !== -1) {
                i = end;
                resetValue();
                continue;
            }
        }
        if (ch === '{') {
            depth++;
            word = '';
            lastWord = '';
            last = ch;
            i++;
            continue;
        }
        if (ch === '}') {
            if (expressions.length && expressions[expressions.length - 1] === depth) {
                expressions.pop();
                depth--;
                templates.push(true);
                resetValue();
                i++;
                continue;
            }
            depth--;
            if (depth === 0) return source.slice(start, i + 1);
            word = '';
            lastWord = '';
            last = ch;
            i++;
            continue;
        }
        if (IDENTIFIER_CHAR_RE.test(ch)) {
            word += ch;
            last = ch;
            i++;
            continue;
        }
        if (/\s/.test(ch)) {
            finishWord();
            i++;
            continue;
        }
        finishWord();
        last = ch;
        i++;
    }
    return '';
}

/** 提取 pageMeta 的对象字面量源码（保留换行与注释，供路由表内联使用） */
function readPageMetaSource(file) {
    try {
        const source = fs.readFileSync(file, 'utf8');
        const matched = source.match(PAGE_META_DECL_RE);
        if (!matched) return '';
        const start = matched.index + matched[0].length - 1;
        const metaSource = extractObjectLiteral(source, start);
        if (!metaSource) {
            console.warn(`[open-admin] 无法解析页面 pageMeta，已回退为默认元信息：${file}`);
        }
        return metaSource;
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

function generateRoutesModule(root, {lazy = true} = {}) {
    const seen = new Set();
    const imports = lazy ? [`import React from 'react';`] : [];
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
        const importPath = JSON.stringify(toImportPath(root, file));
        if (lazy) {
            // 页面按需加载：只把 pageMeta 内联进路由表，避免首屏打包全部页面
            imports.push(`const P${i} = React.lazy(() => import(${importPath}));`);
        } else {
            imports.push(`import P${i} from ${importPath};`);
        }
        entries.push(`    {path: ${JSON.stringify(routePath)}, component: P${i}, meta: __resolvePageMeta({pageMeta: ${metaSource || '{}'}}, ${JSON.stringify(defaults)})},`);
    });
    return `${imports.join('\n')}\n\n${PAGE_META_HELPER}\n\nexport default [\n${entries.join('\n')}\n];\n`;
}

export default function openAdmin(options = {}) {
    const {chunkSplit = true, lazy = true} = options;
    let root;
    let isBuild = false;
    return {
        name: 'open-admin',

        config(userConfig) {
            if (!chunkSplit || hasOwnChunking(userConfig)) return;
            return {
                build: {
                    rolldownOptions: {
                        output: {
                            codeSplitting: {groups: DEFAULT_CHUNK_GROUPS},
                        },
                    },
                },
            };
        },

        configResolved(resolved) {
            root = resolved.root;
            isBuild = resolved.command === 'build';
        },

        transformIndexHtml() {
            if (!isBuild) return;
            return [{tag: 'script', children: PRELOAD_ERROR_SCRIPT, injectTo: 'head-prepend'}];
        },

        resolveId(id) {
            if (id === VIRTUAL_ID) return RESOLVED_ID;
        },

        load(id) {
            if (id === RESOLVED_ID) return generateRoutesModule(root, {lazy});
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
