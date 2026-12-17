#!/usr/bin/env node

import fs from 'node:fs'
import path from 'node:path'
import {fileURLToPath} from 'node:url'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const PACKAGE_JSON_PATH = 'web/package.json'
const PYTHON_INIT_PATH = 'python/src/open_admin/__init__.py'
const EXCLUDE_DIRS = new Set(['node_modules', '.git', '.svn', 'target', '.mvn', 'dist', 'build', '.gradle'])
const MAVEN_VERSION_RE = /^\d+\.\d+\.\d+(?:-SNAPSHOT|-(?:a|b|rc)\d+)?$/
const NPM_VERSION_RE = /^\d+\.\d+\.\d+(?:-SNAPSHOT(?:\.(?:0|[1-9]\d*))?|-(?:a|b|rc)\d+)?$/
const VERSION_PATTERN = String.raw`\d+\.\d+\.\d+(?:-SNAPSHOT(?:\.\d+)?|-(?:a|b|rc)\d+)?`
const PYTHON_VERSION_PATTERN = String.raw`\d+\.\d+\.\d+(?:\.dev\d+)?`

export function getChildModuleDirs(rootPomContent) {
    const modulesMatch = rootPomContent.match(/<modules>([\s\S]*?)<\/modules>/)
    if (!modulesMatch) return new Set()
    return new Set([...modulesMatch[1].matchAll(/<module>(.*?)<\/module>/g)].map(match => match[1].trim()))
}

export function replaceRootPomVersion(content, version) {
    const parentMatch = content.match(/<parent>[\s\S]*?<\/parent>/)
    const pattern = new RegExp(`(<version>)${VERSION_PATTERN}(</version>)`)
    const replacement = `$1${version}$2`
    if (!parentMatch) return content.replace(pattern, replacement)
    const placeholder = '<!--__PARENT_BLOCK__-->'
    const hidden = content.replace(parentMatch[0], placeholder)
    return hidden.replace(pattern, replacement).replace(placeholder, parentMatch[0])
}

export function replaceChildModuleVersion(content, version) {
    const pattern = new RegExp(`(<parent>[\\s\\S]*?<version>)${VERSION_PATTERN}(</version>[\\s\\S]*?</parent>)`)
    return content.replace(pattern, `$1${version}$2`)
}

export function replacePackageJsonVersion(content, version) {
    const pattern = new RegExp(`("version":\\s*")${VERSION_PATTERN}(")`)
    return content.replace(pattern, `$1${version}$2`)
}

export function normalizePreviewVersion(version) {
    const match = /^(\d+\.\d+\.\d+)(a|b|rc)(\d+)$/.exec(version)
    return match ? `${match[1]}-${match[2]}${match[3]}` : version
}

export function isPreviewVersion(version) {
    return /^\d+\.\d+\.\d+-(?:a|b|rc)\d+$/.test(version)
}

export function toPythonVersion(version) {
    if (!MAVEN_VERSION_RE.test(version)) return null
    if (version.endsWith('-SNAPSHOT')) return `${version.slice(0, -'-SNAPSHOT'.length)}.dev0`
    const preview = /^(\d+\.\d+\.\d+)-(a|b|rc)(\d+)$/.exec(version)
    if (preview) return `${preview[1]}${preview[2]}${preview[3]}`
    return version
}

export function replacePythonVersion(content, version) {
    const pattern = new RegExp(`(__version__\\s*=\\s*")${PYTHON_VERSION_PATTERN}(")`)
    return content.replace(pattern, `$1${version}$2`)
}

export function findPomFiles(directory = ROOT) {
    const results = []
    let entries
    try {
        entries = fs.readdirSync(directory, {withFileTypes: true})
    } catch {
        return results
    }
    for (const entry of entries) {
        if (EXCLUDE_DIRS.has(entry.name)) continue
        const absolutePath = path.join(directory, entry.name)
        if (entry.isDirectory()) {
            results.push(...findPomFiles(absolutePath))
        } else if (entry.name === 'pom.xml') {
            results.push(absolutePath)
        }
    }
    return results
}

export function parseArgs(argv) {
    let newVersion
    let npmVersion
    for (let i = 0; i < argv.length; i += 1) {
        const arg = argv[i]
        if (arg === '--npm-version') {
            if (i + 1 >= argv.length) return {error: '--npm-version requires a value'}
            npmVersion = argv[++i]
        } else if (arg.startsWith('--npm-version=')) {
            npmVersion = arg.slice('--npm-version='.length)
        } else if (!newVersion) {
            newVersion = arg
        } else {
            return {error: `unknown argument: ${arg}`}
        }
    }
    if (!newVersion) return {error: 'provide a version, for example: node scripts/bump-version.mjs 3.4.0'}
    newVersion = normalizePreviewVersion(newVersion)
    if (!MAVEN_VERSION_RE.test(newVersion)) {
        return {error: `invalid Maven version: ${newVersion}, expected x.y.z, x.y.z-SNAPSHOT or x.y.z-{a,b,rc}N`}
    }
    npmVersion ||= newVersion
    if (!NPM_VERSION_RE.test(npmVersion)) {
        return {error: `invalid npm version: ${npmVersion}, expected x.y.z, x.y.z-SNAPSHOT, x.y.z-SNAPSHOT.N or x.y.z-{a,b,rc}N`}
    }
    return {newVersion, npmVersion}
}

export function main(argv = process.argv.slice(2)) {
    const parsed = parseArgs(argv)
    if (parsed.error) {
        console.error(`ERROR: ${parsed.error}`)
        return 1
    }
    const {newVersion, npmVersion} = parsed
    const pythonVersion = toPythonVersion(newVersion)
    console.log(`\nBumping version to ${newVersion} (npm: ${npmVersion}, python: ${pythonVersion})\n`)

    const rootPomPath = path.join(ROOT, 'pom.xml')
    let rootPomContent
    try {
        rootPomContent = fs.readFileSync(rootPomPath, 'utf8')
    } catch {
        console.error('ERROR: root pom.xml not found')
        return 1
    }
    const childModuleDirs = getChildModuleDirs(rootPomContent)
    console.log(`Child modules (${childModuleDirs.size}): ${[...childModuleDirs].sort().join(', ') || 'none'}\n`)

    let updatedCount = 0
    for (const absolutePath of findPomFiles()) {
        const content = fs.readFileSync(absolutePath, 'utf8')
        const relativePath = path.relative(ROOT, absolutePath).split(path.sep).join('/')
        const parentPath = path.relative(ROOT, path.dirname(absolutePath)).split(path.sep).join('/')
        let type
        let newContent
        if (relativePath === 'pom.xml') {
            type = 'root pom'
            newContent = replaceRootPomVersion(content, newVersion)
        } else if (childModuleDirs.has(parentPath)) {
            type = 'child module'
            newContent = replaceChildModuleVersion(content, newVersion)
        } else {
            type = 'other pom'
            newContent = replaceRootPomVersion(content, newVersion)
        }
        if (content === newContent) {
            console.log(`SKIP [${type}] version not found: ${relativePath}`)
            continue
        }
        fs.writeFileSync(absolutePath, newContent, 'utf8')
        console.log(`OK   [${type}] ${relativePath}`)
        updatedCount += 1
    }

    const packagePath = path.join(ROOT, PACKAGE_JSON_PATH)
    if (fs.existsSync(packagePath)) {
        const content = fs.readFileSync(packagePath, 'utf8')
        const newContent = replacePackageJsonVersion(content, npmVersion)
        if (content === newContent) {
            console.log(`SKIP package.json version not found: ${PACKAGE_JSON_PATH}`)
        } else {
            fs.writeFileSync(packagePath, newContent, 'utf8')
            console.log(`OK   package.json: ${PACKAGE_JSON_PATH}`)
            updatedCount += 1
        }
    }

    const pythonPath = path.join(ROOT, PYTHON_INIT_PATH)
    if (fs.existsSync(pythonPath)) {
        const content = fs.readFileSync(pythonPath, 'utf8')
        const newContent = replacePythonVersion(content, pythonVersion)
        if (content === newContent) {
            console.log(`SKIP python version not found: ${PYTHON_INIT_PATH}`)
        } else {
            fs.writeFileSync(pythonPath, newContent, 'utf8')
            console.log(`OK   python: ${PYTHON_INIT_PATH} (${pythonVersion})`)
            updatedCount += 1
        }
    }

    console.log(`\nDone. Updated ${updatedCount} file(s).\n`)
    return 0
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
    process.exit(main())
}
